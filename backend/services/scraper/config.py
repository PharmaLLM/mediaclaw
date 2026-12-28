from enum import Enum
from typing import Optional


class ScraperStrategy(str, Enum):
    HTTP = "http"
    PLAYWRIGHT = "playwright"
    CRAWL4AI = "crawl4ai"
    AUTO = "auto"


class ScraperConfig:
    DEFAULT_TIMEOUT: int = 30000
    DEFAULT_CONCURRENCY: int = 3
    DEFAULT_USER_AGENT: str = (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    )
    MAX_RETRIES: int = 3
    RETRY_DELAY: float = 2.0
    PROXY_POOL: Optional[list[str]] = None
    STEALTH_MODE: bool = True
    CACHE_ENABLED: bool = False
    LOG_LEVEL: str = "INFO"
