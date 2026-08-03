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


def test_add_system_addition_does_not_modify_original_system_prompt():
    original_prompt = "你是一个助手"
    cm = ContextManager(system_prompt=original_prompt)
    cm.add_system_addition("Pre-flight Hint: 当前用户权限为管理员")
    assert cm.system_prompt == original_prompt
    msgs = cm.get_messages()
    assert msgs[0]["role"] == "system"
    assert msgs[0]["content"] == original_prompt
    assert msgs[-1]["role"] == "system"
    assert msgs[-1]["content"] == "Pre-flight Hint: 当前用户权限为管理员"
    assert cm.message_count == 2


def test_add_system_addition_triggers_truncate_if_needed():
    cm = ContextManager(system_prompt="system", max_messages=4)
    cm.add_user_message("u1")
    cm.add_assistant_message("a1")
    assert cm.message_count == 3
    cm.add_system_addition("extra hint")
    assert cm.message_count <= 4
    assert cm.get_messages()[0]["role"] == "system"
    assert cm.get_messages()[-1]["role"] == "system"
    assert cm.get_messages()[-1]["content"] == "extra hint"
