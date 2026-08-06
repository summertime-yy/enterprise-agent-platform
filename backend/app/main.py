from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from .config import settings
from .database import engine, Base
from .api.auth import router as auth_router
from .api.chat import (
    router as chat_router,
    reset_conversation_cache,
    get_executor_code_version,
)
from .api.worklogs import router as worklogs_router
from .api.employees import router as employees_router
from .api.tasks import router as tasks_router
from .api.export import router as export_router
from .api.performance import router as performance_router
from .api.feedback import router as feedback_router

Base.metadata.create_all(bind=engine)

app = FastAPI(title=settings.app_name)


@app.on_event("startup")
def _on_startup_clear_stale_conversations():
    """启动/热重载启动时清空会话缓存，避免旧版本 SafeReActExecutor 被意外复用。"""
    reset_conversation_cache()


# CORS配置
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 注册路由
app.include_router(auth_router)
app.include_router(chat_router)
app.include_router(worklogs_router)
app.include_router(employees_router)
app.include_router(tasks_router)
app.include_router(export_router)
app.include_router(performance_router)
app.include_router(feedback_router)


@app.get("/health")
def health_check():
    key_tail = (settings.llm_api_key or "")
    if len(key_tail) > 4:
        key_tail = key_tail[-4:]
    return {
        "status": "ok",
        "app": settings.app_name,
        "executor_code_version": get_executor_code_version(),
        "llm_provider": settings.llm_provider or "",
        "llm_model": settings.llm_model or "",
        "llm_base_url": settings.llm_base_url or "",
        "llm_api_key_last4": key_tail or "",
    }


@app.get("/api/version")
def get_version():
    return {
        "version": "1.0.0",
        "name": settings.app_name,
        "executor_code_version": get_executor_code_version(),
    }
