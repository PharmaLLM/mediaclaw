from functools import wraps
from loguru import logger
from models.schemas import ErrorResponse


def handle_agent_errors(func):
    @wraps(func)
    async def wrapper(*args, **kwargs):
        try:
            return await func(*args, **kwargs)
        except Exception as e:
            logger.error(f"API error in {func.__name__}: {e}")
            return ErrorResponse(error="处理请求时发生错误，请稍后重试")
    return wrapper


def get_agents_by_keyword(keyword: str) -> list[dict]:
    from agents.base import AgentRegistry
    agents = []
    for agent_cls in AgentRegistry.get_all():
        instance = agent_cls()
        if keyword in instance.name.lower():
            agents.append({
                "name": instance.name,
                "description": instance.description,
                "intents": instance.supported_intents,
            })
    return agents
