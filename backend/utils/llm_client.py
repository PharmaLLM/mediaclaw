from langchain_openai import ChatOpenAI
from langchain_core.messages import AIMessage, AIMessageChunk
from models.config import get_settings
from loguru import logger


class MockLLM:
    def __init__(self):
        self.tool_calls = []

    def invoke(self, prompt):
        if isinstance(prompt, list):
            return AIMessage(content="LLM API 未配置，使用模拟响应。请配置 DASHSCOPE_API_KEY 启用真实 AI 功能。")
        return AIMessage(content="LLM API 未配置，使用模拟响应。请配置 DASHSCOPE_API_KEY 启用真实 AI 功能。")

    async def ainvoke(self, prompt):
        return self.invoke(prompt)

    def stream(self, prompt):
        yield AIMessageChunk(content="开发模式响应。")

    async def astream(self, prompt):
        yield AIMessageChunk(content="开发模式响应。")

    def bind_tools(self, tools, **kwargs):
        return self


_llm_cache: dict[tuple, object] = {}


def _create_llm(streaming: bool = False, temperature: float = 0.7):
    cache_key = (streaming, temperature)
    if cache_key in _llm_cache:
        return _llm_cache[cache_key]

    settings = get_settings()

    if not settings.API_KEY or settings.API_KEY == "sk-xxx":
        logger.warning("API_KEY not configured, using mock LLM for development")
        llm = MockLLM()
        _llm_cache[cache_key] = llm
        return llm

    base_url = settings.BASE_URL
    if base_url.endswith("/chat/completions"):
        base_url = base_url[: -len("/chat/completions")]
        logger.warning(f"Stripped /chat/completions from BASE_URL, using: {base_url}")

    llm = ChatOpenAI(
        base_url=base_url,
        model=settings.MODEL,
        api_key=settings.API_KEY,
        temperature=temperature,
        streaming=streaming,
    )
    _llm_cache[cache_key] = llm
    return llm


def get_llm(streaming: bool = True, temperature: float = 0.7):
    return _create_llm(streaming=streaming, temperature=temperature)


def get_llm_no_stream(temperature: float = 0.7):
    return _create_llm(streaming=False, temperature=temperature)
