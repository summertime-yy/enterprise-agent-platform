from fastapi import APIRouter, Depends, Query, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
import asyncio
import json
import uuid
import time
from typing import Dict, Tuple, Any, List

from ..database import get_db
from ..dependencies import get_current_user
from ..models.user import User
from ..schemas.chat import ChatRequest
from ..schemas.conversation import ConversationListItem, MessageResponse, UpdateTitleRequest
from ..services.chat_service import (
    create_conversation,
    get_conversation_by_session_id,
    list_conversations,
    update_conversation_title,
    delete_conversation,
    add_message,
    load_messages_to_context,
    generate_title_from_message,
)
from ..data.permission_filter import PermissionScope
from ..agent.llm_provider import get_llm_provider
from ..agent.tool_registry import ToolRegistry
from ..agent.tools.query_worklogs import QueryWorklogsTool
from ..agent.tools.query_employees import QueryEmployeesTool
from ..agent.tools.query_tasks import QueryTasksTool
from ..agent.tools.export_excel import ExportExcelTool
from ..agent.tools.query_performance import QueryPerformanceTool
from ..agent.tools.text_to_sql import TextToSQLTool
from ..agent.react_executor import SafeReActExecutor

router = APIRouter(prefix="/api/chat", tags=["chat"])

# 每次模块（重新）加载时生成一个新的 code_version；用于 uvicorn --reload
# 后缓存里的旧 SafeReActExecutor（基于 react_executor.py 旧版本）不会再被命中。
_EXECUTOR_CODE_VERSION: str = f"v-{int(time.time() * 1000)}-{uuid.uuid4().hex[:6]}"

# 内存中的会话存储（生产环境应使用Redis或数据库）
# key: conversation_id, value: tuple(version, executor)
_conversations: Dict[str, Tuple[str, SafeReActExecutor]] = {}
# 会话用户映射，用于权限校验
_conversation_users: Dict[str, int] = {}


def get_executor_code_version() -> str:
    """用于健康检查/调试"""
    return _EXECUTOR_CODE_VERSION


def reset_conversation_cache() -> None:
    """清空全局会话缓存（应用启动时调用，避免热重载旧代码executor被复用）"""
    _conversations.clear()
    _conversation_users.clear()


def _create_executor(current_user: User) -> SafeReActExecutor:
    """创建执行器实例"""
    scope = PermissionScope(
        user_id=str(current_user.id),
        role=current_user.role,
        dept_lv2=current_user.dept_lv2,
        username=current_user.username
    )

    llm = get_llm_provider()
    registry = ToolRegistry()

    # 注册基础工具
    registry.register(QueryWorklogsTool(scope))
    registry.register(QueryEmployeesTool(scope))
    registry.register(QueryTasksTool(scope))
    registry.register(ExportExcelTool(scope))
    registry.register(QueryPerformanceTool(scope))

    # 仅管理员注册Text-to-SQL工具
    if scope.role == "admin":
        registry.register(TextToSQLTool(scope, llm))

    return SafeReActExecutor(llm, registry, scope)


def _get_or_create_executor(
    current_user: User,
    db: Session,
    conversation_id: str = None,
) -> Tuple[SafeReActExecutor, str, bool]:
    """获取或创建执行器，返回 (executor, session_id, is_new)。

    关键保障：若缓存命中时发现 version 不匹配（模块已热重载），视为旧代码 executor 失效 → 强制重建。
    """
    if conversation_id and conversation_id in _conversations:
        stored_version, cached_exec = _conversations[conversation_id]
        if (
            stored_version == _EXECUTOR_CODE_VERSION
            and _conversation_users.get(conversation_id) == current_user.id
        ):
            return cached_exec, conversation_id, False

        del _conversations[conversation_id]
        _conversation_users.pop(conversation_id, None)

    if conversation_id:
        conv = get_conversation_by_session_id(db, conversation_id, current_user.id)
        if conv:
            executor = _create_executor(current_user)
            load_messages_to_context(db, conversation_id, current_user.id, executor.context)
            _conversations[conversation_id] = (_EXECUTOR_CODE_VERSION, executor)
            _conversation_users[conversation_id] = current_user.id
            return executor, conversation_id, False

    new_conv = create_conversation(db, current_user.id)
    new_id = new_conv.session_id
    executor = _create_executor(current_user)
    _conversations[new_id] = (_EXECUTOR_CODE_VERSION, executor)
    _conversation_users[new_id] = current_user.id

    if len(_conversations) > 100:
        oldest_key = next(iter(_conversations))
        del _conversations[oldest_key]
        del _conversation_users[oldest_key]

    return executor, new_id, True


def _persist_dialogue_flow(
    db: Session,
    session_id: str,
    user_id: int,
    user_message: str,
    is_new_conversation: bool,
):
    """返回一个包装器函数，用于在SSE流中收集事件并持久化消息。"""
    conv = get_conversation_by_session_id(db, session_id, user_id)
    if not conv:
        return None, lambda ev: None

    conversation_db_id = conv.id

    if is_new_conversation and user_message:
        title = generate_title_from_message(user_message)
        conv.title = title
        db.commit()

    add_message(db, conversation_db_id, "user", user_message)

    assistant_content_parts = []
    assistant_thinking = None
    current_tool_calls = []
    current_tool_call_id = None
    current_tool_name = None

    def handle_event(event: dict):
        nonlocal assistant_content_parts, assistant_thinking
        nonlocal current_tool_calls, current_tool_call_id, current_tool_name

        evt_type = event.get("type")

        if evt_type == "thought" or evt_type == "thought_final":
            content = event.get("content", "")
            if content and not content.startswith("[Pre-flight Hint]"):
                assistant_thinking = content

        elif evt_type == "tool_call":
            tc_id = event.get("tool_call_id", "")
            tc_name = event.get("tool", "")
            tc_params = event.get("params", {})
            current_tool_calls.append({
                "id": tc_id,
                "name": tc_name,
                "arguments": tc_params,
            })

        elif evt_type == "tool_result":
            tc_id = current_tool_calls[-1]["id"] if current_tool_calls else ""
            tc_name = event.get("tool", "")
            result_data = event.get("result", "")
            if isinstance(result_data, (dict, list)):
                result_str = json.dumps(result_data, ensure_ascii=False)
            else:
                result_str = str(result_data)
            add_message(
                db, conversation_db_id, "tool", result_str,
                tool_call_id=tc_id, tool_name=tc_name
            )

        elif evt_type == "content":
            assistant_content_parts.append(event.get("content", ""))

        elif evt_type == "done":
            full_content = "".join(assistant_content_parts)
            msg = add_message(
                db, conversation_db_id, "assistant", full_content,
                tool_calls=current_tool_calls if current_tool_calls else None,
                thinking=assistant_thinking,
            )
            event["message_id"] = msg.id

    return conversation_db_id, handle_event


@router.post("/stream")
async def chat_stream_post(
    request: ChatRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """对话API - POST版本"""
    executor, conv_id, is_new = _get_or_create_executor(current_user, db, request.conversation_id)

    async def event_generator():
        yield f"data: {json.dumps({'type': 'conversation_id', 'conversation_id': conv_id}, ensure_ascii=False)}\n\n"

        _, handle_event = _persist_dialogue_flow(
            db, conv_id, current_user.id, request.message, is_new
        )

        try:
            async for event in executor.run(request.message):
                handle_event(event)
                yield f"data: {json.dumps(event, ensure_ascii=False)}\n\n"
                await asyncio.sleep(0)
        except Exception as e:
            err_ev = {"type": "error", "error": str(e), "message": str(e)}
            yield f"data: {json.dumps(err_ev, ensure_ascii=False)}\n\n"

    return StreamingResponse(event_generator(), media_type="text/event-stream")


@router.get("/stream")
async def chat_stream_get(
    message: str = Query(..., description="用户消息"),
    conversation_id: str = Query(None, description="会话ID，用于多轮对话"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """对话API - GET版本（用于EventSource）"""
    executor, conv_id, is_new = _get_or_create_executor(current_user, db, conversation_id)

    async def event_generator():
        yield f"data: {json.dumps({'type': 'conversation_id', 'conversation_id': conv_id}, ensure_ascii=False)}\n\n"

        _, handle_event = _persist_dialogue_flow(
            db, conv_id, current_user.id, message, is_new
        )

        try:
            async for event in executor.run(message):
                handle_event(event)
                yield f"data: {json.dumps(event, ensure_ascii=False)}\n\n"
                await asyncio.sleep(0)
        except Exception as e:
            err_ev = {"type": "error", "error": str(e), "message": str(e)}
            yield f"data: {json.dumps(err_ev, ensure_ascii=False)}\n\n"

    return StreamingResponse(event_generator(), media_type="text/event-stream")


@router.post("/reset")
async def chat_reset(
    current_user: User = Depends(get_current_user),
    conversation_id: str = Query(None, description="要重置的会话ID"),
    db: Session = Depends(get_db),
):
    """重置会话"""
    if not conversation_id:
        return {"success": False, "message": "会话不存在"}

    conv = get_conversation_by_session_id(db, conversation_id, current_user.id)
    if not conv:
        return {"success": False, "message": "会话不存在"}

    _conversations.pop(conversation_id, None)
    _conversation_users.pop(conversation_id, None)
    return {"success": True, "message": "会话已重置"}


@router.get("/conversations", response_model=List[ConversationListItem])
def get_conversations(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """获取当前用户的会话列表，按 updated_at 降序"""
    convs = list_conversations(db, current_user.id)
    return convs


@router.get("/conversations/{session_id}/messages", response_model=List[MessageResponse])
def get_conversation_messages(
    session_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """获取指定会话的消息列表"""
    conv = get_conversation_by_session_id(db, session_id, current_user.id)
    if not conv:
        raise HTTPException(status_code=404, detail="会话不存在")
    return conv.messages


@router.delete("/conversations/{session_id}")
def delete_conversation_api(
    session_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """删除会话（级联删除消息）"""
    _conversations.pop(session_id, None)
    _conversation_users.pop(session_id, None)
    success = delete_conversation(db, session_id, current_user.id)
    if not success:
        raise HTTPException(status_code=404, detail="会话不存在")
    return {"success": True}


@router.patch("/conversations/{session_id}", response_model=ConversationListItem)
def patch_conversation_title(
    session_id: str,
    request: UpdateTitleRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """更新会话标题"""
    updated = update_conversation_title(db, session_id, current_user.id, request.title)
    if not updated:
        raise HTTPException(status_code=404, detail="会话不存在")
    _conversations.pop(session_id, None)
    _conversation_users.pop(session_id, None)
    return updated
