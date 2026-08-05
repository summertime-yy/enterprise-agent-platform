from sqlalchemy.orm import Session
from typing import Optional, List
from datetime import datetime

from ..models.conversation import Conversation, Message


def create_conversation(db: Session, user_id: int, title: Optional[str] = None) -> Conversation:
    conv_title = title if title else "新对话"
    conv = Conversation(user_id=user_id, title=conv_title)
    db.add(conv)
    db.commit()
    db.refresh(conv)
    return conv


def get_conversation_by_session_id(
    db: Session, session_id: str, user_id: int
) -> Optional[Conversation]:
    return (
        db.query(Conversation)
        .filter(Conversation.session_id == session_id, Conversation.user_id == user_id)
        .first()
    )


def list_conversations(db: Session, user_id: int) -> List[Conversation]:
    return (
        db.query(Conversation)
        .filter(Conversation.user_id == user_id)
        .order_by(Conversation.updated_at.desc())
        .all()
    )


def update_conversation_title(
    db: Session, session_id: str, user_id: int, title: str
) -> Optional[Conversation]:
    conv = get_conversation_by_session_id(db, session_id, user_id)
    if not conv:
        return None
    conv.title = title
    conv.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(conv)
    return conv


def delete_conversation(db: Session, session_id: str, user_id: int) -> bool:
    conv = get_conversation_by_session_id(db, session_id, user_id)
    if not conv:
        return False
    db.delete(conv)
    db.commit()
    return True


def add_message(
    db: Session,
    conversation_id: int,
    role: str,
    content: str,
    **kwargs
) -> Message:
    msg = Message(
        conversation_id=conversation_id,
        role=role,
        content=content,
        tool_calls=kwargs.get("tool_calls"),
        thinking=kwargs.get("thinking"),
        tool_call_id=kwargs.get("tool_call_id"),
        tool_name=kwargs.get("tool_name"),
    )
    db.add(msg)
    db.commit()
    db.refresh(msg)
    return msg


def load_messages_to_context(
    db: Session,
    session_id: str,
    user_id: int,
    context_manager,
) -> int:
    conv = get_conversation_by_session_id(db, session_id, user_id)
    if not conv:
        return 0

    messages = conv.messages
    count = 0
    for msg in messages:
        if msg.role == "user":
            context_manager.add_user_message(msg.content)
            count += 1
        elif msg.role == "assistant":
            tool_calls = msg.tool_calls
            context_manager.add_assistant_message(msg.content, tool_calls=tool_calls)
            count += 1
        elif msg.role == "tool":
            tool_call_id = msg.tool_call_id or ""
            tool_name = msg.tool_name or ""
            context_manager.add_tool_result(tool_call_id, tool_name, msg.content)
            count += 1

    return count


def generate_title_from_message(message: str, max_len: int = 20) -> str:
    if not message or not message.strip():
        return "新对话"
    stripped = message.strip()
    if len(stripped) <= max_len:
        return stripped
    return stripped[:max_len] + "..."
