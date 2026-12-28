import re
import json
from .base import BaseStrategy, Product, Review, PriceData, ContentData
from loguru import logger


class DouyinStrategy(BaseStrategy):
    """抖音平台爬虫策略"""

    def __init__(self):
        super().__init__("douyin")

    async def scrape_products(self, shop_url: str, max_products: int = 50) -> list[Product]:
        try:
            from services.scraper.router import ScraperRouter
            router = ScraperRouter()
            try:
                result = await router.scrape(shop_url, css_selector="[class*='product']")
                if not result.get("success", False):
                    return []
                products = self._parse_products(result)
                if not products:
                    products = await self._llm_parse_products(result)
                return products[:max_products]
            finally:
                await router.close()
        except Exception as e:
            logger.error(f"Douyin scrape_products failed: {e}")
            return []

    async def scrape_reviews(self, product_url: str, max_pages: int = 5) -> list[Review]:
        try:
            from services.scraper.router import ScraperRouter
            router = ScraperRouter()
            try:
                result = await router.scrape(product_url, css_selector="[class*='comment']")
                if not result.get("success", False):
                    return []
                reviews = self._parse_reviews(result)
                if not reviews:
                    reviews = await self._llm_parse_reviews(result)
                return reviews[:max_pages * 20]
            finally:
                await router.close()
        except Exception as e:
            logger.error(f"Douyin scrape_reviews failed: {e}")
            return []

    async def scrape_prices(self, product_url: str) -> PriceData:
        try:
            from services.scraper.router import ScraperRouter
            router = ScraperRouter()
            try:
                result = await router.scrape(product_url, css_selector="[class*='price']")
                if not result.get("success", False):
                    return PriceData(url=product_url, current_price=0.0)
                price_data = self._parse_price_data(product_url, result)
                if price_data.current_price == 0.0:
                    price_data = await self._llm_parse_price(product_url, result)
                return price_data
            finally:
                await router.close()
        except Exception as e:
            logger.error(f"Douyin scrape_prices failed: {e}")
            return PriceData(url=product_url, current_price=0.0)

    async def scrape_content(self, keyword: str, max_items: int = 20) -> list[ContentData]:
        try:
            from services.scraper.router import ScraperRouter
            search_url = f"https://www.douyin.com/search/{keyword}"
            router = ScraperRouter()
            try:
                result = await router.scrape(search_url)
                if not result.get("success", False):
                    return []
                content_list = self._parse_content(result)
                if not content_list:
                    content_list = await self._llm_parse_content(result)
                return content_list[:max_items]
            finally:
                await router.close()
        except Exception as e:
            logger.error(f"Douyin scrape_content failed: {e}")
            return []

    def _parse_products(self, result: dict) -> list[Product]:
        content = result.get("content", "")
        if not content:
            return []
        products = []

        # 抖音商品列表常见模式：标题+价格组合
        # 匹配 "商品名 ¥XX.XX" 或 "商品名 ￥XX" 等格式
        # 注意：标题中允许包含数字（如"维生素B2片"、"999感冒灵"），
        # 因此不排除 \d，而是通过非贪婪匹配 + ¥/￥ 分隔符来分离标题与价格
        price_pattern = re.compile(
            r'(?P<title>[^\n¥￥]{2,80}?)\s*[¥￥]\s*(?P<price>\d+\.?\d*)',
            re.UNICODE
        )
        seen_titles = set()
        for m in price_pattern.finditer(content):
            title = self._clean_text(m.group("title"))
            if not title or title in seen_titles or len(title) < 2:
                continue
            seen_titles.add(title)
            products.append(Product(
                url=result.get("url", ""),
                title=title,
                price=self._parse_price(m.group("price")),
            ))

        # 备选模式：单独的价格行 + 前一行作为标题
        if not products:
            lines = content.split("\n")
            for i, line in enumerate(lines):
                price_match = re.search(r'[¥￥]\s*(\d+\.?\d*)', line)
                if price_match and i > 0:
                    title = self._clean_text(lines[i - 1])
                    if title and len(title) >= 2 and title not in seen_titles:
                        seen_titles.add(title)
                        products.append(Product(
                            url=result.get("url", ""),
                            title=title[:100],
                            price=self._parse_price(price_match.group(1)),
                        ))

        return products

    def _parse_reviews(self, result: dict) -> list[Review]:
        content = result.get("content", "")
        if not content:
            return []
        reviews = []

        # 抖音评论常见模式：用户名+评论内容
        # 匹配 "用户名：评论内容" 或 "用户名 评论内容"
        review_pattern = re.compile(
            r'(?P<author>[\u4e00-\u9fa5\w]{1,20})[：:\s]+(?P<content>[\u4e00-\u9fa5\w\s，。！？、；""''（）【】…—]{5,500})',
            re.UNICODE
        )
        seen = set()
        for m in review_pattern.finditer(content):
            text = self._clean_text(m.group("content"))
            author = self._clean_text(m.group("author"))
            if not text or text in seen or len(text) < 5:
                continue
            seen.add(text)
            reviews.append(Review(
                author=author,
                content=text[:300],
                platform="douyin",
            ))

        # 备选：按行分割，每行作为一条评论
        if not reviews:
            for line in content.split("\n"):
                line = self._clean_text(line)
                if len(line) >= 10 and not re.match(r'^[\d¥￥%]', line):
                    reviews.append(Review(
                        author="匿名用户",
                        content=line[:300],
                        platform="douyin",
                    ))
                    if len(reviews) >= 50:
                        break

        return reviews

    def _parse_price_data(self, url: str, result: dict) -> PriceData:
        content = result.get("content", "")
        if not content:
            return PriceData(url=url, current_price=0.0)

        # 查找价格模式
        prices = re.findall(r'[¥￥]\s*(\d+\.?\d*)', content)
        if not prices:
            prices = re.findall(r'(\d+\.?\d*)\s*元', content)

        if prices:
            current = self._parse_price(prices[0])
            original = self._parse_price(prices[1]) if len(prices) > 1 else None
            discount = None
            if original and original > current and original > 0 and current > 0:
                discount = round(1 - current / original, 2)
            return PriceData(
                url=url,
                current_price=current,
                original_price=original,
                discount=discount,
            )

        return PriceData(url=url, current_price=0.0)

    def _parse_content(self, result: dict) -> list[ContentData]:
        content = result.get("content", "")
        if not content:
            return []
        items = []

        # 抖音搜索结果：标题+互动数据
        # 匹配 "标题 ... 点赞XX 评论XX" 等模式
        block_pattern = re.compile(
            r'(?P<title>[^\n]{5,100})\n.*?(?:点赞|❤|♥)\s*(?P<likes>\d+).*?(?:评论|💬)\s*(?P<comments>\d+)',
            re.DOTALL | re.UNICODE
        )
        for m in block_pattern.finditer(content):
            title = self._clean_text(m.group("title"))
            if not title or len(title) < 3:
                continue
            items.append(ContentData(
                url=result.get("url", ""),
                title=title[:80],
                content_type="video",
                author="",
                likes=int(m.group("likes") or 0),
                comments=int(m.group("comments") or 0),
            ))

        # 备选：简单按标题行提取
        if not items:
            title_pattern = re.compile(r'^#{1,3}\s+(?P<title>.{5,80})$', re.MULTILINE | re.UNICODE)
            for m in title_pattern.finditer(content):
                title = self._clean_text(m.group("title"))
                if title and len(title) >= 5:
                    items.append(ContentData(
                        url=result.get("url", ""),
                        title=title[:80],
                        content_type="video",
                        author="",
                    ))

        return items

    async def _llm_parse_products(self, result: dict) -> list[Product]:
        """LLM 辅助解析产品数据"""
        content = result.get("content", "")
        if not content or len(content) < 50:
            return []
        try:
            from utils.llm_client import get_llm_no_stream
            llm = get_llm_no_stream()
            prompt = f"""从以下抖音页面内容中提取商品信息，返回 JSON 数组。
每个商品包含 title(商品名), price(价格，数字), category(分类，如有)。
只返回 JSON 数组，不要其他内容。如果无法提取，返回空数组 []。

页面内容（前2000字）：
{content[:2000]}"""
            response = await llm.ainvoke(prompt)
            text = response.content.strip()
            if text.startswith("```"):
                text = text.split("\n", 1)[-1]
            if text.endswith("```"):
                text = text.rsplit("\n", 1)[0]
            items = json.loads(text)
            return [
                Product(
                    url=result.get("url", ""),
                    title=item.get("title", ""),
                    price=float(item.get("price", 0)),
                    category=item.get("category"),
                )
                for item in items if item.get("title")
            ]
        except Exception as e:
            logger.warning(f"Douyin LLM parse products failed: {e}")
            return []

    async def _llm_parse_reviews(self, result: dict) -> list[Review]:
        """LLM 辅助解析评论数据"""
        content = result.get("content", "")
        if not content or len(content) < 50:
            return []
        try:
            from utils.llm_client import get_llm_no_stream
            llm = get_llm_no_stream()
            prompt = f"""从以下抖音页面内容中提取评论信息，返回 JSON 数组。
每条评论包含 author(用户名), content(评论内容), sentiment(positive/neutral/negative)。
只返回 JSON 数组，不要其他内容。如果无法提取，返回空数组 []。

页面内容（前2000字）：
{content[:2000]}"""
            response = await llm.ainvoke(prompt)
            text = response.content.strip()
            if text.startswith("```"):
                text = text.split("\n", 1)[-1]
            if text.endswith("```"):
                text = text.rsplit("\n", 1)[0]
            items = json.loads(text)
            return [
                Review(
                    author=item.get("author", "匿名用户"),
                    content=item.get("content", ""),
                    sentiment=item.get("sentiment"),
                    platform="douyin",
                )
                for item in items if item.get("content")
            ]
        except Exception as e:
            logger.warning(f"Douyin LLM parse reviews failed: {e}")
            return []

    async def _llm_parse_price(self, url: str, result: dict) -> PriceData:
        """LLM 辅助解析价格数据"""
        content = result.get("content", "")
        if not content or len(content) < 50:
            return PriceData(url=url, current_price=0.0)
        try:
            from utils.llm_client import get_llm_no_stream
            llm = get_llm_no_stream()
            prompt = f"""从以下页面内容中提取产品价格信息，返回 JSON。
包含 current_price(当前价格), original_price(原价，如有), discount(折扣，如有)。
只返回 JSON，不要其他内容。如果无法提取价格，返回 {{"current_price": 0}}。

页面内容（前1500字）：
{content[:1500]}"""
            response = await llm.ainvoke(prompt)
            text = response.content.strip()
            if text.startswith("```"):
                text = text.split("\n", 1)[-1]
            if text.endswith("```"):
                text = text.rsplit("\n", 1)[0]
            data = json.loads(text)
            return PriceData(
                url=url,
                current_price=float(data.get("current_price", 0)),
                original_price=float(data["original_price"]) if "original_price" in data else None,
                discount=float(data["discount"]) if "discount" in data else None,
            )
        except Exception as e:
            logger.warning(f"Douyin LLM parse price failed: {e}")
            return PriceData(url=url, current_price=0.0)

    async def _llm_parse_content(self, result: dict) -> list[ContentData]:
        """LLM 辅助解析内容数据"""
        content = result.get("content", "")
        if not content or len(content) < 50:
            return []
        try:
            from utils.llm_client import get_llm_no_stream
            llm = get_llm_no_stream()
            prompt = f"""从以下抖音搜索结果页面中提取内容信息，返回 JSON 数组。
每条包含 title(标题), author(作者), likes(点赞数), comments(评论数), shares(转发数)。
只返回 JSON 数组，不要其他内容。如果无法提取，返回空数组 []。

页面内容（前2000字）：
{content[:2000]}"""
            response = await llm.ainvoke(prompt)
            text = response.content.strip()
            if text.startswith("```"):
                text = text.split("\n", 1)[-1]
            if text.endswith("```"):
                text = text.rsplit("\n", 1)[0]
            items = json.loads(text)
            return [
                ContentData(
                    url=result.get("url", ""),
                    title=item.get("title", ""),
                    content_type="video",
                    author=item.get("author", ""),
                    likes=int(item.get("likes", 0)),
                    comments=int(item.get("comments", 0)),
                    shares=int(item.get("shares", 0)),
                )
                for item in items if item.get("title")
            ]
        except Exception as e:
            logger.warning(f"Douyin LLM parse content failed: {e}")
            return []
