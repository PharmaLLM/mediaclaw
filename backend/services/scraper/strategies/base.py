from abc import ABC, abstractmethod
from typing import Optional
from dataclasses import dataclass, field


@dataclass
class Product:
    """药品/产品数据模型"""
    url: str
    title: str
    price: float = 0.0
    currency: str = "CNY"
    rating: Optional[float] = None
    reviews_count: Optional[int] = None
    image_url: Optional[str] = None
    category: Optional[str] = None  # 治疗领域
    company: Optional[str] = None   # 药企
    approval_status: Optional[str] = None  # 审批状态
    market_share: Optional[float] = None
    raw_data: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "url": self.url, "title": self.title, "price": self.price,
            "currency": self.currency, "rating": self.rating,
            "reviews_count": self.reviews_count, "image_url": self.image_url,
            "category": self.category, "company": self.company,
            "approval_status": self.approval_status, "market_share": self.market_share,
        }


@dataclass
class Review:
    """评论/互动数据模型"""
    author: str
    content: str
    rating: Optional[float] = None
    date: Optional[str] = None
    helpful_count: Optional[int] = None
    sentiment: Optional[str] = None
    platform: Optional[str] = None
    raw_data: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "author": self.author, "content": self.content,
            "rating": self.rating, "date": self.date,
            "helpful_count": self.helpful_count, "sentiment": self.sentiment,
            "platform": self.platform,
        }


@dataclass
class PriceData:
    """价格数据模型"""
    url: str
    current_price: float
    original_price: Optional[float] = None
    currency: str = "CNY"
    discount: Optional[float] = None
    raw_data: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "url": self.url, "current_price": self.current_price,
            "original_price": self.original_price, "currency": self.currency,
            "discount": self.discount,
        }


@dataclass
class ContentData:
    """社交媒体内容数据模型（医药新媒体特有）"""
    url: str
    title: str
    content_type: str  # video, article, image, note
    author: str
    likes: int = 0
    comments: int = 0
    shares: int = 0
    views: int = 0
    publish_date: Optional[str] = None
    tags: list[str] = field(default_factory=list)
    kol_name: Optional[str] = None
    engagement_rate: Optional[float] = None
    raw_data: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "url": self.url, "title": self.title, "content_type": self.content_type,
            "author": self.author, "likes": self.likes, "comments": self.comments,
            "shares": self.shares, "views": self.views, "publish_date": self.publish_date,
            "tags": self.tags, "kol_name": self.kol_name,
            "engagement_rate": self.engagement_rate,
        }


class BaseStrategy(ABC):
    """基础策略抽象类"""

    def __init__(self, name: str):
        self.name = name

    @abstractmethod
    async def scrape_products(self, shop_url: str, max_products: int = 50) -> list[Product]:
        """抓取竞品产品信息"""
        pass

    @abstractmethod
    async def scrape_reviews(self, product_url: str, max_pages: int = 5) -> list[Review]:
        """抓取评论/互动"""
        pass

    @abstractmethod
    async def scrape_prices(self, product_url: str) -> PriceData:
        """抓取价格信息"""
        pass

    async def scrape_content(self, keyword: str, max_items: int = 20) -> list[ContentData]:
        """抓取社交媒体内容（可选实现）"""
        return []

    def _clean_text(self, text: str) -> str:
        if not text:
            return ""
        return " ".join(text.split())

    def _parse_price(self, price_str: str) -> float:
        if not price_str:
            return 0.0
        cleaned = price_str.replace("￥", "").replace("¥", "").replace(",", "").replace(" ", "")
        try:
            return float(cleaned)
        except ValueError:
            return 0.0

    def __repr__(self) -> str:
        return f"<{self.__class__.__name__}>"
