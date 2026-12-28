from .base import BaseStrategy, Product, Review, PriceData, ContentData


class StrategyRegistry:
    _strategies: dict[str, type[BaseStrategy]] = {}

    @classmethod
    def register(cls, name: str, strategy_cls: type[BaseStrategy]):
        cls._strategies[name] = strategy_cls

    @classmethod
    def get(cls, name: str) -> BaseStrategy | None:
        strategy_cls = cls._strategies.get(name)
        if strategy_cls:
            return strategy_cls()
        return None

    @classmethod
    def list_platforms(cls) -> list[str]:
        return list(cls._strategies.keys())


# Auto-register strategies
try:
    from .douyin import DouyinStrategy
    StrategyRegistry.register("douyin", DouyinStrategy)
except ImportError:
    pass

try:
    from .xiaohongshu import XiaohongshuStrategy
    StrategyRegistry.register("xiaohongshu", XiaohongshuStrategy)
except ImportError:
    pass

try:
    from .weibo import WeiboStrategy
    StrategyRegistry.register("weibo", WeiboStrategy)
except ImportError:
    pass
