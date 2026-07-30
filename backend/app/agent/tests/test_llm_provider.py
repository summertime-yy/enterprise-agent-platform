import pytest
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", ".."))

from app.agent.llm_provider import MockProvider, LLMResponse, ToolCall


@pytest.mark.asyncio
async def test_mock_provider_chat():
    provider = MockProvider("你好，这是测试")
    response = await provider.chat([{"role": "user", "content": "hi"}])
    assert isinstance(response, LLMResponse)
    assert response.content == "你好，这是测试"
    assert response.tool_calls == []


@pytest.mark.asyncio
async def test_mock_provider_stream():
    provider = MockProvider("hi")
    chunks = []
    async for chunk in provider.chat_stream([{"role": "user", "content": "hi"}]):
        chunks.append(chunk)
    content_chunks = [c for c in chunks if c["type"] == "content"]
    done_chunks = [c for c in chunks if c["type"] == "done"]
    assert len(content_chunks) == 2
    assert len(done_chunks) == 1


def test_tool_call_model():
    tc = ToolCall(id="call_1", name="test_tool", arguments={"param": "value"})
    assert tc.name == "test_tool"
    assert tc.arguments["param"] == "value"
