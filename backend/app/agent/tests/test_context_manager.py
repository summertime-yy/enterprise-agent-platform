import pytest
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", ".."))

from app.agent.context_manager import ContextManager


def test_init_with_system_prompt():
    cm = ContextManager(system_prompt="你是一个助手")
    assert cm.message_count == 1
    assert cm.get_messages()[0]["role"] == "system"


def test_add_user_message():
    cm = ContextManager(system_prompt="test")
    cm.add_user_message("你好")
    assert cm.message_count == 2
    assert cm.get_messages()[-1]["role"] == "user"


def test_sliding_window_truncation():
    cm = ContextManager(system_prompt="system", max_messages=6)
    for i in range(10):
        cm.add_user_message(f"user msg {i}")
        cm.add_assistant_message(f"assistant msg {i}")
    assert cm.message_count <= 6
    assert cm.get_messages()[0]["role"] == "system"


def test_clear_keeps_system():
    cm = ContextManager(system_prompt="sys")
    cm.add_user_message("hi")
    cm.add_assistant_message("hello")
    cm.clear()
    assert cm.message_count == 1
    assert cm.get_messages()[0]["role"] == "system"
