from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from .config import settings
from .database import engine, Base
from .api.auth import router as auth_router
from .api.chat import router as chat_router
from .api.worklogs import router as worklogs_router
from .api.employees import router as employees_router
from .api.tasks import router as tasks_router
from .api.export import router as export_router

Base.metadata.create_all(bind=engine)

app = FastAPI(title=settings.app_name)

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


@app.get("/health")
def health_check():
    return {"status": "ok", "app": settings.app_name}


@app.get("/api/version")
def get_version():
    return {"version": "1.0.0", "name": settings.app_name}
