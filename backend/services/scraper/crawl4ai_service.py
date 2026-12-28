from typing import Optional
from loguru import logger

try:
    from crawl4ai import AsyncWebCrawler
    CRAWL4AI_AVAILABLE = True
except ImportError:
    CRAWL4AI_AVAILABLE = False


class Crawl4AIService:
    """Crawl4AI 服务封装"""

    def __init__(self, stealth: bool = True, cache_enabled: bool = False):
        self.stealth = stealth
        self.cache_enabled = cache_enabled
        self._crawler = None

    async def _get_crawler(self):
        if not CRAWL4AI_AVAILABLE:
            raise RuntimeError("crawl4ai not installed. Install with: pip install crawl4ai")
        if self._crawler is None:
            self._crawler = AsyncWebCrawler()
            await self._crawler.start()
        return self._crawler

    async def scrape_single(self, url: str, css_selector: Optional[str] = None) -> dict:
        try:
            crawler = await self._get_crawler()
            result = await crawler.arun(url=url, css_selector=css_selector)
            return {
                "url": url,
                "content": getattr(result, "markdown", "") or getattr(result, "cleaned_html", ""),
                "success": getattr(result, "success", True),
                "status_code": getattr(result, "status_code", 200),
            }
        except Exception as e:
            logger.error(f"Crawl4AI scrape failed for {url}: {e}")
            return {"url": url, "content": "", "success": False, "error": str(e)}

    async def scrape_with_js(self, url: str, js_code: str = "", css_selector: Optional[str] = None) -> dict:
        try:
            crawler = await self._get_crawler()
            result = await crawler.arun(url=url, js_code=js_code, css_selector=css_selector)
            return {
                "url": url,
                "content": getattr(result, "markdown", "") or getattr(result, "cleaned_html", ""),
                "success": getattr(result, "success", True),
            }
        except Exception as e:
            logger.error(f"Crawl4AI JS scrape failed for {url}: {e}")
            return {"url": url, "content": "", "success": False, "error": str(e)}

    async def scrape_batch(self, urls: list[str], concurrency: int = 3) -> list[dict]:
        results = []
        for url in urls:
            result = await self.scrape_single(url)
            results.append(result)
        return results

    async def close(self):
        if self._crawler:
            try:
                await self._crawler.close()
            except Exception:
                pass
            self._crawler = None
        logger.info("Crawl4AI service closed")
