from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
import json
import uuid
import time
from typing import Dict, Tuple, Any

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
    conversation_id: str = None
) -> Tuple[SafeReActExecutor, str]:
    """获取或创建执行器，返回 (executor, conversation_id)。

    关键保障：若缓存命中时发现 version 不匹配（模块已热重载），视为旧代码 executor 失效 → 强制重建。
    """
    if conversation_id and conversation_id in _conversations:
        stored_version, cached_exec = _conversations[conversation_id]
        if (
            stored_version == _EXECUTOR_CODE_VERSION
            and _conversation_users.get(conversation_id) == current_user.id
        ):
            return cached_exec, conversation_id

        # 版本不一致或权限校验失败：清理脏缓存，后续按新会话创建
        del _conversations[conversation_id]
        _conversation_users.pop(conversation_id, None)

    # 创建新会话
    new_id = conversation_id or str(uuid.uuid4())
    executor = _create_executor(current_user)
    _conversations[new_id] = (_EXECUTOR_CODE_VERSION, executor)
    _conversation_users[new_id] = current_user.id

    # 限制会话数量，防止内存泄漏（最多保留100个会话）
    if len(_conversations) > 100:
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
