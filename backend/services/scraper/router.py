from typing import Optional
from loguru import logger

from .config import ScraperConfig, ScraperStrategy
from .anti_scrape import ProxyPool, FingerprintRotator
from .crawl4ai_service import Crawl4AIService, CRAWL4AI_AVAILABLE


class ScraperRouter:
    """爬虫路由器 - 根据URL和策略自动选择爬取方式"""

    # 中文社交平台域名映射
    PLATFORM_DOMAINS = {
        "douyin.com": "douyin",
        "www.douyin.com": "douyin",
        "xiaohongshu.com": "xiaohongshu",
        "www.xiaohongshu.com": "xiaohongshu",
        "weibo.com": "weibo",
        "www.weibo.com": "weibo",
        "s.weibo.com": "weibo",
    }

    def __init__(
        self,
        strategy: ScraperStrategy = ScraperStrategy.AUTO,
        config: Optional[ScraperConfig] = None,
        proxy_pool: Optional[ProxyPool] = None,
    ):
        self.strategy = strategy
        self.config = config or ScraperConfig()
        self.proxy_pool = proxy_pool or ProxyPool(self.config.PROXY_POOL)
        self.fingerprint_rotator = FingerprintRotator()
        self._crawl4ai: Optional[Crawl4AIService] = None

    def _detect_platform(self, url: str) -> Optional[str]:
        """从URL检测平台"""
        from urllib.parse import urlparse
        parsed = urlparse(url)
        hostname = parsed.hostname or ""
        # 精确匹配
        if hostname in self.PLATFORM_DOMAINS:
            return self.PLATFORM_DOMAINS[hostname]
        # 后缀匹配
        for domain, platform in self.PLATFORM_DOMAINS.items():
            if hostname.endswith(domain):
                return platform
        return None

    def _auto_detect_strategy(self, url: str) -> ScraperStrategy:
        """根据URL自动检测最佳策略"""
        platform = self._detect_platform(url)
        # 中文社交平台需要 JS 渲染，优先使用 crawl4ai
        if platform in ("douyin", "xiaohongshu", "weibo"):
            if CRAWL4AI_AVAILABLE:
                return ScraperStrategy.CRAWL4AI
            return ScraperStrategy.PLAYWRIGHT
        # 默认使用 crawl4ai
        if CRAWL4AI_AVAILABLE:
            return ScraperStrategy.CRAWL4AI
        return ScraperStrategy.HTTP

    async def scrape(
        self,
        url: str,
        css_selector: Optional[str] = None,
        js_code: Optional[str] = None,
        strategy: Optional[ScraperStrategy] = None,
    ) -> dict:
        """统一爬取入口"""
        effective_strategy = strategy or self.strategy
        if effective_strategy == ScraperStrategy.AUTO:
            effective_strategy = self._auto_detect_strategy(url)

        logger.info(f"Scraping {url} with strategy={effective_strategy.value}")

        if effective_strategy == ScraperStrategy.CRAWL4AI:
            return await self._scrape_with_crawl4ai(url, css_selector, js_code)
        elif effective_strategy == ScraperStrategy.PLAYWRIGHT:
            return await self._scrape_with_playwright(url, css_selector)
        else:
            return await self._scrape_with_http(url)

    async def _scrape_with_crawl4ai(
        self,
        url: str,
        css_selector: Optional[str] = None,
        js_code: Optional[str] = None,
    ) -> dict:
        """使用 Crawl4AI 爬取"""
        if not CRAWL4AI_AVAILABLE:
            logger.warning("Crawl4AI not available, falling back to HTTP")
            return await self._scrape_with_http(url)

        if self._crawl4ai is None:
            self._crawl4ai = Crawl4AIService(
                stealth=self.config.STEALTH_MODE,
                cache_enabled=self.config.CACHE_ENABLED,
            )

        if js_code:
            return await self._crawl4ai.scrape_with_js(url, js_code, css_selector)
        return await self._crawl4ai.scrape_single(url, css_selector)

    async def _scrape_with_playwright(
        self,
        url: str,
        css_selector: Optional[str] = None,
    ) -> dict:
        """使用 Playwright 爬取（需要安装 playwright）"""
        try:
            from playwright.async_api import async_playwright

            fingerprint = self.fingerprint_rotator.get_fingerprint()
            headers = self.fingerprint_rotator.get_headers()
            proxy = self.proxy_pool.get_random()

            async with async_playwright() as p:
                launch_args = {
                    "headless": True,
                    "args": ["--disable-blink-features=AutomationControlled"],
                }
                if proxy:
                    launch_args["proxy"] = {"server": proxy}

                browser = await p.chromium.launch(**launch_args)
                context = await browser.new_context(
                    user_agent=fingerprint["user_agent"],
                    viewport=fingerprint["viewport"],
                    locale="zh-CN",
                    timezone_id=fingerprint["timezone"],
                    extra_http_headers=headers,
                )
                page = await context.new_page()

                try:
                    await page.goto(url, timeout=self.config.DEFAULT_TIMEOUT, wait_until="domcontentloaded")
                    await page.wait_for_timeout(2000)

                    if css_selector:
                        content = await page.query_selector(css_selector)
                        if content:
                            text = await content.inner_text()
                        else:
                            text = await page.content()
                    else:
                        text = await page.content()

                    if proxy:
                        self.proxy_pool.mark_success(proxy)

                    return {
                        "url": url,
                        "content": text,
                        "success": True,
                        "strategy": "playwright",
                    }
                except Exception as e:
                    if proxy:
                        self.proxy_pool.mark_failed(proxy)
                    raise
                finally:
                    await browser.close()

        except ImportError:
            logger.error("Playwright not installed. Install with: pip install playwright && playwright install")
            return {"url": url, "content": "", "success": False, "error": "playwright not installed"}
        except Exception as e:
            logger.error(f"Playwright scrape failed for {url}: {e}")
            return {"url": url, "content": "", "success": False, "error": str(e)}

    async def _scrape_with_http(self, url: str) -> dict:
        """使用 HTTP 请求爬取"""
        import httpx

        headers = self.fingerprint_rotator.get_headers()
        proxy = self.proxy_pool.get_random()

        try:
            async with httpx.AsyncClient(
                timeout=self.config.DEFAULT_TIMEOUT / 1000,
                proxy=proxy,
                follow_redirects=True,
            ) as client:
                response = await client.get(url, headers=headers)
                if proxy:
                    self.proxy_pool.mark_success(proxy)
                return {
                    "url": url,
                    "content": response.text,
                    "success": True,
                    "status_code": response.status_code,
                    "strategy": "http",
                }
        except Exception as e:
            if proxy:
                self.proxy_pool.mark_failed(proxy)
            logger.error(f"HTTP scrape failed for {url}: {e}")
            return {"url": url, "content": "", "success": False, "error": str(e)}

    async def scrape_batch(
        self,
        urls: list[str],
        strategy: Optional[ScraperStrategy] = None,
        concurrency: Optional[int] = None,
    ) -> list[dict]:
        """批量爬取"""
        import asyncio

        conc = concurrency or self.config.DEFAULT_CONCURRENCY
        semaphore = asyncio.Semaphore(conc)

        async def _limited_scrape(url: str) -> dict:
            async with semaphore:
                return await self.scrape(url, strategy=strategy)

        tasks = [_limited_scrape(url) for url in urls]
        return await asyncio.gather(*tasks)

    async def close(self):
        """清理资源"""
        if self._crawl4ai:
            await self._crawl4ai.close()
            self._crawl4ai = None
        logger.info("ScraperRouter closed")
