import pytest
from sqlalchemy import create_engine, inspect
from sqlalchemy.orm import sessionmaker
import sys
import os
import uuid

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app.database import Base
from app.models import User, Conversation, Message
from app.services.auth_service import create_user

TEST_DB_URL = "sqlite:///./test_chat_persistence.db"


@pytest.fixture
def db_session():
    engine = create_engine(TEST_DB_URL, connect_args={"check_same_thread": False})
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)
    db = TestingSessionLocal()
    user1 = create_user(db, "user1", "pass123", role="employee")
    user2 = create_user(db, "user2", "pass123", role="employee")
    yield db
    db.close()
    Base.metadata.drop_all(bind=engine)


def test_conversation_has_session_id_field(db_session):
    inspector = inspect(db_session.bind)
    columns = [c["name"] for c in inspector.get_columns("conversations")]
    assert "session_id" in columns, "Conversation表缺少session_id字段"

    session_id_col = None
    for c in inspector.get_columns("conversations"):
        if c["name"] == "session_id":
            session_id_col = c
            break
    assert session_id_col is not None

    assert session_id_col["nullable"] or "default" in session_id_col
    assert len(str(session_id_col.get("type", ""))) > 0


def test_message_has_tool_fields(db_session):
    inspector = inspect(db_session.bind)
    columns = [c["name"] for c in inspector.get_columns("messages")]
    assert "tool_call_id" in columns, "Message表缺少tool_call_id字段"
    assert "tool_name" in columns, "Message表缺少tool_name字段"

    tool_call_id_col = None
    tool_name_col = None
    for c in inspector.get_columns("messages"):
        if c["name"] == "tool_call_id":
            tool_call_id_col = c
        if c["name"] == "tool_name":
            tool_name_col = c
    assert tool_call_id_col is not None
    assert tool_name_col is not None
    assert tool_call_id_col["nullable"] is True
    assert tool_name_col["nullable"] is True


def test_create_conversation(db_session):
    from app.services.chat_service import create_conversation

    user = db_session.query(User).filter_by(username="user1").first()
    conv = create_conversation(db_session, user.id, title="测试对话")
    assert conv.id is not None
    assert conv.user_id == user.id
    assert conv.title == "测试对话"
    assert conv.session_id is not None
    assert len(conv.session_id) > 0

    conv2 = create_conversation(db_session, user.id)
    assert conv2.title == "新对话"
    assert conv2.session_id != conv.session_id


def test_get_conversation_by_session_id(db_session):
    from app.services.chat_service import create_conversation, get_conversation_by_session_id

    user1 = db_session.query(User).filter_by(username="user1").first()
    user2 = db_session.query(User).filter_by(username="user2").first()

    conv = create_conversation(db_session, user1.id, title="用户1的对话")
    sid = conv.session_id

    found = get_conversation_by_session_id(db_session, sid, user1.id)
    assert found is not None
    assert found.id == conv.id

    not_found = get_conversation_by_session_id(db_session, sid, user2.id)
    assert not_found is None

    not_found2 = get_conversation_by_session_id(db_session, "nonexistent", user1.id)
    assert not_found2 is None


def test_list_conversations_ordered_by_updated_at(db_session):
    from app.services.chat_service import create_conversation, list_conversations, update_conversation_title
    from datetime import datetime, timedelta

    user1 = db_session.query(User).filter_by(username="user1").first()
    user2 = db_session.query(User).filter_by(username="user2").first()

    conv1 = create_conversation(db_session, user1.id, title="对话1")
    conv2 = create_conversation(db_session, user1.id, title="对话2")
    conv3 = create_conversation(db_session, user2.id, title="用户2的对话")

    conv1.updated_at = datetime.utcnow() - timedelta(hours=2)
    conv2.updated_at = datetime.utcnow() - timedelta(hours=1)
    db_session.commit()

    convs = list_conversations(db_session, user1.id)
    assert len(convs) == 2
    assert convs[0].title == "对话2"
    assert convs[1].title == "对话1"

    convs2 = list_conversations(db_session, user2.id)
    assert len(convs2) == 1
    assert convs2[0].title == "用户2的对话"


def test_update_conversation_title(db_session):
    from app.services.chat_service import create_conversation, update_conversation_title, get_conversation_by_session_id

    user1 = db_session.query(User).filter_by(username="user1").first()
    user2 = db_session.query(User).filter_by(username="user2").first()

    conv = create_conversation(db_session, user1.id, title="原标题")
    sid = conv.session_id

    updated = update_conversation_title(db_session, sid, user1.id, "新标题")
    assert updated is not None
    assert updated.title == "新标题"

    found = get_conversation_by_session_id(db_session, sid, user1.id)
    assert found.title == "新标题"

    result = update_conversation_title(db_session, sid, user2.id, "越权修改")
    assert result is None


def test_delete_conversation(db_session):
    from app.services.chat_service import (
        create_conversation, add_message, delete_conversation,
        get_conversation_by_session_id, list_conversations
    )

    user1 = db_session.query(User).filter_by(username="user1").first()
    user2 = db_session.query(User).filter_by(username="user2").first()

    conv = create_conversation(db_session, user1.id, title="待删除")
    sid = conv.session_id
    add_message(db_session, conv.id, "user", "你好")
    add_message(db_session, conv.id, "assistant", "你好，有什么可以帮你？")

    result = delete_conversation(db_session, sid, user2.id)
    assert result is False

    result = delete_conversation(db_session, sid, user1.id)
    assert result is True

    found = get_conversation_by_session_id(db_session, sid, user1.id)
    assert found is None

    convs = list_conversations(db_session, user1.id)
    assert len(convs) == 0

    msg_count = db_session.query(Message).filter_by(conversation_id=conv.id).count()
    assert msg_count == 0


def test_add_message_and_load_to_context(db_session):
    from app.services.chat_service import (
        create_conversation, add_message, load_messages_to_context
    )
    from app.agent.context_manager import ContextManager

    user1 = db_session.query(User).filter_by(username="user1").first()

    conv = create_conversation(db_session, user1.id)

    msg1 = add_message(db_session, conv.id, "user", "你好，请介绍一下自己")
    assert msg1.id is not None
    assert msg1.role == "user"
    assert msg1.content == "你好，请介绍一下自己"

    msg2 = add_message(
        db_session, conv.id, "assistant",
        "我是AI助手",
        tool_calls=[{"id": "call_1", "name": "test_tool", "arguments": "{}"}],
        thinking="让我想想怎么回答"
    )
    assert msg2.role == "assistant"
    assert msg2.tool_calls is not None
    assert msg2.thinking == "让我想想怎么回答"

    msg3 = add_message(
        db_session, conv.id, "tool",
        "工具结果内容",
        tool_call_id="call_1",
        tool_name="test_tool"
    )
    assert msg3.role == "tool"
    assert msg3.tool_call_id == "call_1"
    assert msg3.tool_name == "test_tool"

    cm = ContextManager(system_prompt="你是一个助手")
    count = load_messages_to_context(db_session, conv.session_id, user1.id, cm)
    assert count == 3

    messages = cm.get_messages()
    assert len(messages) == 4

    assert messages[0]["role"] == "system"
    assert messages[1]["role"] == "user"
    assert messages[1]["content"] == "你好，请介绍一下自己"
    assert messages[2]["role"] == "assistant"
    assert messages[2]["content"] == "我是AI助手"
    assert "tool_calls" in messages[2]
    assert messages[3]["role"] == "tool"
    assert messages[3]["tool_call_id"] == "call_1"


def test_load_messages_to_context_nonexistent_session(db_session):
    from app.services.chat_service import load_messages_to_context
    from app.agent.context_manager import ContextManager

    user1 = db_session.query(User).filter_by(username="user1").first()
    cm = ContextManager(system_prompt="你是一个助手")
    count = load_messages_to_context(db_session, "nonexistent_session_id", user1.id, cm)
    assert count == 0
    messages = cm.get_messages()
    assert len(messages) == 1
    assert messages[0]["role"] == "system"


def test_generate_title_from_message_empty():
    from app.services.chat_service import generate_title_from_message

    assert generate_title_from_message("") == "新对话"
    assert generate_title_from_message("   ") == "新对话"
    assert generate_title_from_message(None) == "新对话"


def test_generate_title_from_message_exactly_20_chars():
    from app.services.chat_service import generate_title_from_message

    title_20 = "一二三四五六七八九十十一十二十三十四十五"
    assert len(title_20) == 20
    result = generate_title_from_message(title_20)
    assert result == title_20
    assert not result.endswith("...")


def test_generate_title_from_message_21_chars():
    from app.services.chat_service import generate_title_from_message

    title_21 = "一二三四五六七八九十一二三四五六七八九十一"
    assert len(title_21) == 21
    result = generate_title_from_message(title_21)
    assert len(result) == 23
    assert result.endswith("...")
    assert result[:20] == title_21[:20]
