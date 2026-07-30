from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
import json
import uuid
from typing import Dict

from ..database import get_db
from ..dependencies import get_current_user
from ..models.user import User
from ..schemas.chat import ChatRequest
from ..data.permission_filter import PermissionScope
from ..agent.llm_provider import get_llm_provider
from ..agent.tool_registry import ToolRegistry
from ..agent.tools.query_worklogs import QueryWorklogsTool
from ..agent.tools.query_employees import QueryEmployeesTool
from ..agent.tools.query_tasks import QueryTasksTool
from ..agent.tools.export_excel import ExportExcelTool
from ..agent.tools.text_to_sql import TextToSQLTool
from ..agent.react_executor import SafeReActExecutor

router = APIRouter(prefix="/api/chat", tags=["chat"])

# 内存中的会话存储（生产环境应使用Redis或数据库）
# key: conversation_id, value: executor instance
_conversations: Dict[str, SafeReActExecutor] = {}
# 会话用户映射，用于权限校验
_conversation_users: Dict[str, int] = {}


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

    # 仅管理员注册Text-to-SQL工具
    if scope.role == "admin":
        registry.register(TextToSQLTool(scope, llm))

    return SafeReActExecutor(llm, registry, scope)


def _get_or_create_executor(
    current_user: User,
    conversation_id: str = None
) -> tuple:
    """获取或创建执行器，返回 (executor, conversation_id)"""
    if conversation_id and conversation_id in _conversations:
        # 校验会话归属
        if _conversation_users.get(conversation_id) == current_user.id:
            return _conversations[conversation_id], conversation_id

    # 创建新会话
    new_id = conversation_id or str(uuid.uuid4())
    executor = _create_executor(current_user)
    _conversations[new_id] = executor
    _conversation_users[new_id] = current_user.id

    # 限制会话数量，防止内存泄漏（最多保留100个会话）
    if len(_conversations) > 100:
        # 移除最早的会话
        oldest_key = next(iter(_conversations))
        del _conversations[oldest_key]
        del _conversation_users[oldest_key]

    return executor, new_id


@router.post("/stream")
async def chat_stream_post(
    request: ChatRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """对话API - POST版本"""
    executor, conv_id = _get_or_create_executor(current_user, request.conversation_id)

    async def event_generator():
        # 先发送会话ID
        yield f"data: {json.dumps({'type': 'conversation_id', 'conversation_id': conv_id}, ensure_ascii=False)}\n\n"

        async for event in executor.run(request.message):
            yield f"data: {json.dumps(event, ensure_ascii=False)}\n\n"

    return StreamingResponse(event_generator(), media_type="text/event-stream")


@router.get("/stream")
async def chat_stream_get(
    message: str = Query(..., description="用户消息"),
    conversation_id: str = Query(None, description="会话ID，用于多轮对话"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """对话API - GET版本（用于EventSource）"""
    executor, conv_id = _get_or_create_executor(current_user, conversation_id)

    async def event_generator():
        # 先发送会话ID
        yield f"data: {json.dumps({'type': 'conversation_id', 'conversation_id': conv_id}, ensure_ascii=False)}\n\n"

        async for event in executor.run(message):
            yield f"data: {json.dumps(event, ensure_ascii=False)}\n\n"

    return StreamingResponse(event_generator(), media_type="text/event-stream")


@router.post("/reset")
async def chat_reset(
    current_user: User = Depends(get_current_user),
    conversation_id: str = Query(None, description="要重置的会话ID"),
):
    """重置会话"""
    if conversation_id and conversation_id in _conversations:
        if _conversation_users.get(conversation_id) == current_user.id:
            del _conversations[conversation_id]
            del _conversation_users[conversation_id]
            return {"success": True, "message": "会话已重置"}
    return {"success": False, "message": "会话不存在"}
