from abc import ABC, abstractmethod
from typing import List, Dict, Any, AsyncGenerator, Optional
import json
import httpx
from ..config import settings


class ToolCall:
    """工具调用结果"""
    def __init__(self, id: str, name: str, arguments: Dict[str, Any]):
        self.id = id
        self.name = name
        self.arguments = arguments


class LLMResponse:
    """LLM响应封装"""
    def __init__(self, content: str = "", tool_calls: List[ToolCall] = None):
        self.content = content
        self.tool_calls = tool_calls or []


class LLMProvider(ABC):
    """LLM Provider抽象基类"""

    @abstractmethod
    async def chat_stream(
        self,
        messages: List[Dict[str, Any]],
        tools: List[Dict[str, Any]] = None,
        temperature: float = 0.7,
    ) -> AsyncGenerator[Dict[str, Any], None]:
        pass

    @abstractmethod
    async def chat(
        self,
        messages: List[Dict[str, Any]],
        tools: List[Dict[str, Any]] = None,
        temperature: float = 0.7,
    ) -> LLMResponse:
        pass

    def supports_native_function_calling(self) -> bool:
        return True


class MockProvider(LLMProvider):
    """Mock Provider - 用于测试"""
    def __init__(self, mock_response: str = "这是一个测试回复"):
        self.mock_response = mock_response

    async def chat_stream(self, messages, tools=None, temperature=0.7):
        for char in self.mock_response:
            yield {"type": "content", "content": char}
        yield {"type": "done"}

    async def chat(self, messages, tools=None, temperature=0.7) -> LLMResponse:
        return LLMResponse(content=self.mock_response)


class QwenProvider(LLMProvider):
    """通义千问Provider - OpenAI兼容格式"""
    def __init__(self):
        self.api_key = settings.llm_api_key
        self.base_url = settings.llm_base_url or "https://dashscope.aliyuncs.com/compatible-mode/v1"
        self.model = settings.llm_model

    async def chat(
        self,
        messages: List[Dict[str, Any]],
        tools: List[Dict[str, Any]] = None,
        temperature: float = 0.7,
    ) -> LLMResponse:
        url = f"{self.base_url}/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
        }
        if tools:
            payload["tools"] = tools

        async with httpx.AsyncClient(timeout=60.0, trust_env=False) as client:
            response = await client.post(url, headers=headers, json=payload)
            response.raise_for_status()
            data = response.json()

        choice = data["choices"][0]
        message = choice["message"]
        content = message.get("content", "") or ""
        # DeepSeek V4 Flash / R1 系列：正文可能在 reasoning_content，content 为空
        reasoning = message.get("reasoning_content", "") or ""
        if reasoning:
            content = f"{reasoning}\n\n{content}" if content.strip() else reasoning

        tool_calls = []
        if "tool_calls" in message and message["tool_calls"]:
            for tc in message["tool_calls"]:
                try:
                    args = json.loads(tc["function"]["arguments"])
                except (json.JSONDecodeError, KeyError):
                    args = {}
                tool_calls.append(ToolCall(
                    id=tc["id"],
                    name=tc["function"]["name"],
                    arguments=args
                ))

        return LLMResponse(content=content, tool_calls=tool_calls)

    async def chat_stream(
        self,
        messages: List[Dict[str, Any]],
        tools: List[Dict[str, Any]] = None,
        temperature: float = 0.7,
    ) -> AsyncGenerator[Dict[str, Any], None]:
        url = f"{self.base_url}/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
            "stream": True,
        }
        if tools:
            payload["tools"] = tools

        async with httpx.AsyncClient(timeout=60.0) as client:
            async with client.stream("POST", url, headers=headers, json=payload) as response:
                response.raise_for_status()
                async for line in response.aiter_lines():
                    if line.startswith("data: "):
                        data_str = line[6:]
                        if data_str == "[DONE]":
                            yield {"type": "done"}
                            break
                        try:
                            data = json.loads(data_str)
                            if data.get("choices") and len(data["choices"]) > 0:
                                delta = data["choices"][0].get("delta", {})
                                # DeepSeek V4 Flash / R1：先出 reasoning_content，后出 content
                                if "reasoning_content" in delta and delta["reasoning_content"]:
                                    yield {"type": "content", "content": delta["reasoning_content"]}
                                if "content" in delta and delta["content"]:
                                    # 有 reasoning_content 再出 content 时加个分隔
                                    if "reasoning_content" in delta or True:
                                        yield {"type": "content", "content": delta["content"]}
                        except json.JSONDecodeError:
                            continue


class DeepSeekProvider(LLMProvider):
    """DeepSeek Provider - OpenAI兼容格式"""
    def __init__(self):
        self.api_key = settings.llm_api_key
        self.base_url = settings.llm_base_url or "https://api.deepseek.com/v1"
        self.model = settings.llm_model

    async def chat(
        self,
        messages: List[Dict[str, Any]],
        tools: List[Dict[str, Any]] = None,
        temperature: float = 0.7,
    ) -> LLMResponse:
        url = f"{self.base_url}/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
        }
        if tools:
            payload["tools"] = tools

        async with httpx.AsyncClient(timeout=60.0) as client:
            response = await client.post(url, headers=headers, json=payload)
            response.raise_for_status()
            data = response.json()

        choice = data["choices"][0]
        message = choice["message"]
        content = message.get("content", "") or ""
        # DeepSeek V4 Flash / R1 系列：正文可能在 reasoning_content，content 为空
        reasoning = message.get("reasoning_content", "") or ""
        if reasoning:
            content = f"{reasoning}\n\n{content}" if content.strip() else reasoning

        tool_calls = []
        if "tool_calls" in message and message["tool_calls"]:
            for tc in message["tool_calls"]:
                try:
                    args = json.loads(tc["function"]["arguments"])
                except (json.JSONDecodeError, KeyError):
                    args = {}
                tool_calls.append(ToolCall(
                    id=tc["id"],
                    name=tc["function"]["name"],
                    arguments=args
                ))

        return LLMResponse(content=content, tool_calls=tool_calls)

    async def chat_stream(
        self,
        messages: List[Dict[str, Any]],
        tools: List[Dict[str, Any]] = None,
        temperature: float = 0.7,
    ) -> AsyncGenerator[Dict[str, Any], None]:
        url = f"{self.base_url}/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
            "stream": True,
        }
        if tools:
            payload["tools"] = tools

        async with httpx.AsyncClient(timeout=60.0) as client:
            async with client.stream("POST", url, headers=headers, json=payload) as response:
                response.raise_for_status()
                async for line in response.aiter_lines():
                    if line.startswith("data: "):
                        data_str = line[6:]
                        if data_str == "[DONE]":
                            yield {"type": "done"}
                            break
                        try:
                            data = json.loads(data_str)
                            if data.get("choices") and len(data["choices"]) > 0:
                                delta = data["choices"][0].get("delta", {})
                                # DeepSeek V4 Flash / R1：先出 reasoning_content，后出 content
                                if "reasoning_content" in delta and delta["reasoning_content"]:
                                    yield {"type": "content", "content": delta["reasoning_content"]}
                                if "content" in delta and delta["content"]:
                                    # 有 reasoning_content 再出 content 时加个分隔
                                    if "reasoning_content" in delta or True:
                                        yield {"type": "content", "content": delta["content"]}
                        except json.JSONDecodeError:
                            continue


def get_llm_provider() -> LLMProvider:
    """工厂函数：根据配置获取LLM Provider"""
    provider_name = settings.llm_provider.lower()
    if provider_name == "mock":
        return MockProvider()
    elif provider_name == "qwen":
        return QwenProvider()
    elif provider_name in ("deepseek", "custom"):
        # "custom" = 通用 OpenAI 兼容格式（DeepSeek API 也是 OpenAI 兼容）
        return DeepSeekProvider()
    else:
        raise ValueError(f"Unknown LLM provider: {provider_name}")
