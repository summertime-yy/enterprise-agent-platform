import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
import sys
import os
import json

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app.database import Base, get_db
from app.main import app
from app.services.auth_service import create_user
from app.models import User, Conversation, Message

TEST_DB_URL = "sqlite:///./test_conversation_api.db"


@pytest.fixture
def db_session():
    engine = create_engine(TEST_DB_URL, connect_args={"check_same_thread": False})
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)
    db = TestingSessionLocal()
    create_user(db, "alice", "pass123", role="employee")
    create_user(db, "bob", "pass123", role="employee")
    yield db
    db.close()
    Base.metadata.drop_all(bind=engine)


@pytest.fixture
def client(db_session):
    def override_get_db():
        yield db_session
    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


def login(client, username, password):
    resp = client.post("/api/auth/login", json={"username": username, "password": password})
    return resp.json()["access_token"]


def test_list_conversations_api_empty(client):
    token = login(client, "alice", "pass123")
    resp = client.get("/api/chat/conversations", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 200
    data = resp.json()
    assert isinstance(data, list)
    assert len(data) == 0


def test_get_conversation_messages_api(client, db_session):
    from app.services.chat_service import create_conversation, add_message

    token = login(client, "alice", "pass123")
    user = db_session.query(User).filter_by(username="alice").first()

    conv = create_conversation(db_session, user.id, title="测试对话")
    add_message(db_session, conv.id, "user", "你好")
    add_message(db_session, conv.id, "assistant", "你好！")

    resp = client.get(
        f"/api/chat/conversations/{conv.session_id}/messages",
        headers={"Authorization": f"Bearer {token}"}
    )
    assert resp.status_code == 200
    data = resp.json()
    assert isinstance(data, list)
    assert len(data) == 2
    assert data[0]["role"] == "user"
    assert data[0]["content"] == "你好"
    assert data[1]["role"] == "assistant"


def test_delete_conversation_api(client, db_session):
    from app.services.chat_service import create_conversation, add_message

    token = login(client, "alice", "pass123")
    user = db_session.query(User).filter_by(username="alice").first()

    conv = create_conversation(db_session, user.id, title="待删除")
    add_message(db_session, conv.id, "user", "测试")
    sid = conv.session_id

    resp = client.delete(
        f"/api/chat/conversations/{sid}",
        headers={"Authorization": f"Bearer {token}"}
    )
    assert resp.status_code == 200
    assert resp.json()["success"] is True

    found = db_session.query(Conversation).filter_by(session_id=sid).first()
    assert found is None
    msg_count = db_session.query(Message).filter_by(conversation_id=conv.id).count()
    assert msg_count == 0


def test_patch_conversation_title_api(client, db_session):
    from app.services.chat_service import create_conversation

    token = login(client, "alice", "pass123")
    user = db_session.query(User).filter_by(username="alice").first()

    conv = create_conversation(db_session, user.id, title="原标题")
    sid = conv.session_id

    resp = client.patch(
        f"/api/chat/conversations/{sid}",
        json={"title": "新标题"},
        headers={"Authorization": f"Bearer {token}"}
    )
    assert resp.status_code == 200
    assert resp.json()["title"] == "新标题"

    db_session.refresh(conv)
    assert conv.title == "新标题"


def test_permission_isolation_list_conversations(client, db_session):
    from app.services.chat_service import create_conversation

    alice_token = login(client, "alice", "pass123")
    bob_token = login(client, "bob", "pass123")

    alice = db_session.query(User).filter_by(username="alice").first()
    bob = db_session.query(User).filter_by(username="bob").first()

    create_conversation(db_session, alice.id, title="Alice的对话")
    create_conversation(db_session, bob.id, title="Bob的对话")

    resp = client.get("/api/chat/conversations", headers={"Authorization": f"Bearer {alice_token}"})
    assert resp.status_code == 200
    data = resp.json()
    assert len(data) == 1
    assert data[0]["title"] == "Alice的对话"

    resp = client.get("/api/chat/conversations", headers={"Authorization": f"Bearer {bob_token}"})
    assert resp.status_code == 200
    data = resp.json()
    assert len(data) == 1
    assert data[0]["title"] == "Bob的对话"


def test_permission_isolation_cannot_access_other_messages(client, db_session):
    from app.services.chat_service import create_conversation, add_message

    alice_token = login(client, "alice", "pass123")
    bob_token = login(client, "bob", "pass123")

    alice = db_session.query(User).filter_by(username="alice").first()
    conv = create_conversation(db_session, alice.id, title="Alice的私密对话")
    add_message(db_session, conv.id, "user", "私密内容")
    sid = conv.session_id

    resp = client.get(
        f"/api/chat/conversations/{sid}/messages",
        headers={"Authorization": f"Bearer {bob_token}"}
    )
    assert resp.status_code in (403, 404)


def test_permission_isolation_cannot_delete_other_conversation(client, db_session):
    from app.services.chat_service import create_conversation

    alice_token = login(client, "alice", "pass123")
    bob_token = login(client, "bob", "pass123")

    alice = db_session.query(User).filter_by(username="alice").first()
    conv = create_conversation(db_session, alice.id, title="Alice的对话")
    sid = conv.session_id

    resp = client.delete(
        f"/api/chat/conversations/{sid}",
        headers={"Authorization": f"Bearer {bob_token}"}
    )
    assert resp.status_code in (403, 404)

    found = db_session.query(Conversation).filter_by(session_id=sid).first()
    assert found is not None


def test_permission_isolation_cannot_rename_other_conversation(client, db_session):
    from app.services.chat_service import create_conversation

    alice_token = login(client, "alice", "pass123")
    bob_token = login(client, "bob", "pass123")

    alice = db_session.query(User).filter_by(username="alice").first()
    conv = create_conversation(db_session, alice.id, title="Alice的对话")
    sid = conv.session_id

    resp = client.patch(
        f"/api/chat/conversations/{sid}",
        json={"title": "Bob改的标题"},
        headers={"Authorization": f"Bearer {bob_token}"}
    )
    assert resp.status_code in (403, 404)

    db_session.refresh(conv)
    assert conv.title == "Alice的对话"


def parse_sse_events(response):
    events = []
    for line in response.iter_lines():
        if line:
            line_str = line.decode("utf-8") if isinstance(line, bytes) else line
            if line_str.startswith("data: "):
                data_str = line_str[6:]
                if data_str:
                    try:
                        events.append(json.loads(data_str))
                    except json.JSONDecodeError:
                        pass
    return events


def test_chat_stream_creates_conversation_and_persists_messages(client, db_session):
    from unittest.mock import patch, AsyncMock
    from app.agent.context_manager import ContextManager

    token = login(client, "alice", "pass123")
    user = db_session.query(User).filter_by(username="alice").first()

    mock_events = [
        {"type": "thought", "content": "让我来帮你查询一下"},
        {"type": "tool_call", "tool_call_id": "call_abc123", "tool": "query_tasks", "params": {"status": "进行中"}},
        {"type": "tool_result", "tool": "query_tasks", "status": "ok", "result": [{"id": 1, "title": "任务1"}]},
        {"type": "thought_final", "content": "查询完成，正在整理结果"},
        {"type": "content", "content": "你好，"},
        {"type": "content", "content": "查到1个进行中的任务：任务1"},
        {"type": "done"},
    ]

    class MockExecutor:
        def __init__(self):
            self.context = ContextManager(system_prompt="你是一个助手")

        async def run(self, message):
            for event in mock_events:
                yield event

    mock_executor = MockExecutor()

    with patch("app.api.chat._create_executor", return_value=mock_executor):
        response = client.post(
            "/api/chat/stream",
            json={"message": "查询进行中的任务", "conversation_id": None},
            headers={"Authorization": f"Bearer {token}"},
        )

    assert response.status_code == 200
    events = parse_sse_events(response)
    assert len(events) > 0

    conv_id_event = None
    for e in events:
        if e.get("type") == "conversation_id":
            conv_id_event = e
            break
    assert conv_id_event is not None
    session_id = conv_id_event["conversation_id"]
    assert session_id is not None
    assert len(session_id) > 0

    conv = db_session.query(Conversation).filter_by(session_id=session_id).first()
    assert conv is not None
    assert conv.user_id == user.id
    assert conv.title == "查询进行中的任务"

    messages = db_session.query(Message).filter_by(conversation_id=conv.id).order_by(Message.id).all()
    assert len(messages) >= 3

    user_msg = [m for m in messages if m.role == "user"]
    assert len(user_msg) == 1
    assert user_msg[0].content == "查询进行中的任务"

    tool_msg = [m for m in messages if m.role == "tool"]
    assert len(tool_msg) >= 1
    assert tool_msg[0].tool_call_id == "call_abc123"
    assert tool_msg[0].tool_name == "query_tasks"

    assistant_msg = [m for m in messages if m.role == "assistant"]
    assert len(assistant_msg) == 1
    assert "你好" in assistant_msg[0].content
    assert "任务1" in assistant_msg[0].content
    assert assistant_msg[0].tool_calls is not None
    assert len(assistant_msg[0].tool_calls) >= 1
    assert assistant_msg[0].thinking == "查询完成，正在整理结果"


def test_chat_stream_history_recovery(client, db_session):
    from unittest.mock import patch
    from app.agent.context_manager import ContextManager

    token = login(client, "alice", "pass123")
    user = db_session.query(User).filter_by(username="alice").first()

    mock_events_1 = [
        {"type": "content", "content": "你好，我是AI助手"},
        {"type": "done"},
    ]
    mock_events_2 = [
        {"type": "content", "content": "当然可以！"},
        {"type": "done"},
    ]

    call_count = 0
    mock_contexts = []

    class MockExecutor:
        def __init__(self):
            nonlocal call_count
            self.context = ContextManager(system_prompt="你是一个助手")
            mock_contexts.append(self.context)
            self.call_idx = call_count
            call_count += 1

        async def run(self, message):
            events = mock_events_1 if self.call_idx == 0 else mock_events_2
            for event in events:
                yield event

    with patch("app.api.chat._create_executor", side_effect=lambda u: MockExecutor()):
        response1 = client.post(
            "/api/chat/stream",
            json={"message": "你好", "conversation_id": None},
            headers={"Authorization": f"Bearer {token}"},
        )

    events1 = parse_sse_events(response1)
    session_id = None
    for e in events1:
        if e.get("type") == "conversation_id":
            session_id = e["conversation_id"]
            break
    assert session_id is not None

    assert len(mock_contexts) == 1
    assert len(mock_contexts[0].get_messages()) == 1

    with patch("app.api.chat._create_executor", side_effect=lambda u: MockExecutor()):
        from app.api.chat import _conversations, _conversation_users
        _conversations.clear()
        _conversation_users.clear()

        response2 = client.post(
            "/api/chat/stream",
            json={"message": "你能帮我查任务吗", "conversation_id": session_id},
            headers={"Authorization": f"Bearer {token}"},
        )

    events2 = parse_sse_events(response2)
    assert len(events2) > 0

    assert len(mock_contexts) == 2
    messages = mock_contexts[1].get_messages()
    user_msgs = [m for m in messages if m["role"] == "user"]
    assistant_msgs = [m for m in messages if m["role"] == "assistant"]
    assert len(user_msgs) >= 1
    assert user_msgs[0]["content"] == "你好"
    assert len(assistant_msgs) >= 1
    assert "你好，我是AI助手" in assistant_msgs[0]["content"]


def test_chat_reset_with_db_session(client, db_session):
    from app.services.chat_service import create_conversation

    token = login(client, "alice", "pass123")
    user = db_session.query(User).filter_by(username="alice").first()

    conv = create_conversation(db_session, user.id, title="测试重置对话")
    sid = conv.session_id

    resp = client.post(
        f"/api/chat/reset?conversation_id={sid}",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["success"] is True
    assert "已重置" in data["message"]

    found = db_session.query(Conversation).filter_by(session_id=sid).first()
    assert found is not None


def test_chat_reset_other_user_forbidden(client, db_session):
    from app.services.chat_service import create_conversation

    alice_token = login(client, "alice", "pass123")
    bob_token = login(client, "bob", "pass123")

    alice = db_session.query(User).filter_by(username="alice").first()
    conv = create_conversation(db_session, alice.id, title="Alice的对话")
    sid = conv.session_id

    resp = client.post(
        f"/api/chat/reset?conversation_id={sid}",
        headers={"Authorization": f"Bearer {bob_token}"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["success"] is False

    found = db_session.query(Conversation).filter_by(session_id=sid).first()
    assert found is not None
