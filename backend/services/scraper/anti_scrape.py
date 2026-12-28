import random
import hashlib
import time
from typing import Optional

from loguru import logger


# 常用中文浏览器 User-Agent
USER_AGENTS = [
    # Chrome on Windows
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36",
    # Chrome on Mac
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36",
    # Edge on Windows
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36 Edg/120.0.0.0",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36 Edg/119.0.0.0",
    # QQ Browser on Windows
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36 QQBrowser/12.2.5544.400",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36 QQBrowser/12.1.5500.400",
    # QQ Browser on Mac
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36 QQBrowser/12.2.5544.400",
    # Sogou Browser
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36 SE 2.X MetaSr 1.0",
]

# 语言偏好（中文优先）
LANGUAGES = [
    "zh-CN,zh;q=0.9,en;q=0.8",
    "zh-CN,zh;q=0.9",
    "zh-CN,zh;q=0.8,en-US;q=0.6,en;q=0.4",
    "zh-CN,zh;q=0.9,en-US;q=0.7,en;q=0.5",
]

# 时区偏好（中国时区优先）
TIMEZONES = [
    "Asia/Shanghai",
    "Asia/Chongqing",
    "Asia/Hong_Kong",
    "Asia/Taipei",
]


class ProxyPool:
    """代理池管理"""

    def __init__(self, proxies: Optional[list[str]] = None):
        self._proxies: list[str] = proxies or []
        self._index = 0
        self._fail_count: dict[str, int] = {}
        self._max_fails = 3

    def add(self, proxy: str) -> None:
        if proxy not in self._proxies:
            self._proxies.append(proxy)

    def remove(self, proxy: str) -> None:
        if proxy in self._proxies:
            self._proxies.remove(proxy)
        self._fail_count.pop(proxy, None)

    def get_next(self) -> Optional[str]:
        if not self._proxies:
            return None
        available = [p for p in self._proxies if self._fail_count.get(p, 0) < self._max_fails]
        if not available:
            # 所有代理都失败过，重置计数
            self._fail_count.clear()
            available = self._proxies[:]
        proxy = available[self._index % len(available)]
        self._index += 1
        return proxy

    def get_random(self) -> Optional[str]:
        if not self._proxies:
            return None
        available = [p for p in self._proxies if self._fail_count.get(p, 0) < self._max_fails]
        if not available:
            self._fail_count.clear()
            available = self._proxies[:]
        return random.choice(available)

    def mark_failed(self, proxy: str) -> None:
        self._fail_count[proxy] = self._fail_count.get(proxy, 0) + 1
        logger.warning(f"Proxy {proxy} failed (count: {self._fail_count[proxy]})")

    def mark_success(self, proxy: str) -> None:
        self._fail_count.pop(proxy, None)

    @property
    def size(self) -> int:
        return len(self._proxies)

    @property
    def available_count(self) -> int:
        return len([p for p in self._proxies if self._fail_count.get(p, 0) < self._max_fails])


class FingerprintRotator:
    """浏览器指纹轮换器"""

    def __init__(self):
        self._session_id: Optional[str] = None
        self._rotation_interval = 300  # 5分钟轮换一次

    def get_fingerprint(self) -> dict:
        """生成随机浏览器指纹"""
        return {
            "user_agent": random.choice(USER_AGENTS),
            "accept_language": random.choice(LANGUAGES),
            "timezone": random.choice(TIMEZONES),
            "viewport": random.choice([
                {"width": 1920, "height": 1080},
                {"width": 1366, "height": 768},
                {"width": 1536, "height": 864},
                {"width": 1440, "height": 900},
                {"width": 1280, "height": 720},
            ]),
            "platform": random.choice(["Win32", "MacIntel"]),
            "webgl_vendor": random.choice([
                "Google Inc. (NVIDIA)",
                "Google Inc. (Intel)",
                "Google Inc. (AMD)",
            ]),
            "color_depth": random.choice([24, 32]),
            "device_memory": random.choice([4, 8, 16]),
            "hardware_concurrency": random.choice([4, 8, 12, 16]),
        }

    def get_headers(self) -> dict:
        """生成随机请求头"""
        fingerprint = self.get_fingerprint()
        return {
            "User-Agent": fingerprint["user_agent"],
            "Accept-Language": fingerprint["accept_language"],
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
            "Accept-Encoding": "gzip, deflate, br",
            "Connection": "keep-alive",
            "Upgrade-Insecure-Requests": "1",
            "Sec-Fetch-Dest": "document",
            "Sec-Fetch-Mode": "navigate",
            "Sec-Fetch-Site": "none",
            "Sec-Fetch-User": "?1",
            "Cache-Control": "max-age=0",
        }

    def generate_session_id(self) -> str:
        """生成唯一会话ID"""
        raw = f"{time.time()}-{random.random()}"
        self._session_id = hashlib.md5(raw.encode()).hexdigest()[:16]
        return self._session_id

    @property
    def session_id(self) -> Optional[str]:
        return self._session_id

    def should_rotate(self) -> bool:
        """检查是否需要轮换指纹"""
        return True  # 每次请求都轮换
