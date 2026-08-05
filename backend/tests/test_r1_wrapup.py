import pytest
import subprocess
import sys
import os
import csv
import json
import tempfile
import shutil
from pathlib import Path

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

SCRIPT_PATH = os.path.join(os.path.dirname(__file__), "..", "scripts", "seed_demo_data.py")
FRONTEND_LOGIN_PATH = os.path.join(
    os.path.dirname(__file__), "..", "..", "frontend", "src", "pages", "Login.jsx"
)
CSV_FILES = [
    "employees.csv",
    "worklogs.csv",
    "jira_tasks.csv",
    "monthly_attendances.csv",
    "performance_review_forms.csv",
]


def _count_csv_lines(path):
    with open(path, "r", encoding="utf-8") as f:
        return sum(1 for _ in f)


# ============================================================
# D1 / D2：Seed 脚本 CLI 调用测试
# ============================================================

class TestSeedScriptCLI:
    def _run_seed(self, num_employees, out_dir):
        return subprocess.run(
            [
                sys.executable,
                SCRIPT_PATH,
                "--num-employees",
                str(num_employees),
                "--out-dir",
                out_dir,
                "--reset",
                "--verify",
            ],
            capture_output=True,
            text=True,
            cwd=os.path.join(os.path.dirname(__file__), ".."),
        )

    def test_D1_seed_40_people_exit_code_zero(self):
        """D1: 40人一键跑通，exit code 0"""
        tmpdir = tempfile.mkdtemp(prefix="seed40_")
        try:
            result = self._run_seed(40, tmpdir)
            assert result.returncode == 0, (
                f"seed脚本exit code非0: {result.returncode}\n"
                f"stdout:\n{result.stdout}\n"
                f"stderr:\n{result.stderr}"
            )
            for name in CSV_FILES:
                p = os.path.join(tmpdir, name)
                assert os.path.exists(p), f"缺少文件: {name}"
                lines = _count_csv_lines(p)
                assert lines > 1, f"{name} 行数={lines}，无数据"
        finally:
            shutil.rmtree(tmpdir, ignore_errors=True)

    def test_D2_seed_10_people_employees_11_lines(self):
        """D2: 10人模式 employees.csv 行数=11（10行数据+表头）"""
        tmpdir = tempfile.mkdtemp(prefix="seed10_")
        try:
            result = self._run_seed(10, tmpdir)
            assert result.returncode == 0
            emp_path = os.path.join(tmpdir, "employees.csv")
            lines = _count_csv_lines(emp_path)
            assert lines == 11, f"10人 employees.csv 行数={lines}，期望11"
            for name in CSV_FILES:
                p = os.path.join(tmpdir, name)
                assert _count_csv_lines(p) > 1, f"{name} 无数据行"
        finally:
            shutil.rmtree(tmpdir, ignore_errors=True)

    def test_D2_seed_100_people_employees_101_lines(self):
        """D2: 100人模式 employees.csv 行数=101"""
        tmpdir = tempfile.mkdtemp(prefix="seed100_")
        try:
            result = self._run_seed(100, tmpdir)
            assert result.returncode == 0
            emp_path = os.path.join(tmpdir, "employees.csv")
            lines = _count_csv_lines(emp_path)
            assert lines == 101, f"100人 employees.csv 行数={lines}，期望101"
            for name in CSV_FILES:
                p = os.path.join(tmpdir, name)
                assert _count_csv_lines(p) > 1, f"{name} 无数据行"
        finally:
            shutil.rmtree(tmpdir, ignore_errors=True)


# ============================================================
# A4：后端 SSE 错误边界
# ============================================================

class TestBackendSSEErrorBoundary:
    def test_A4_sse_yields_error_on_llm_crash(self):
        """A4: LLM异常时SSE流yield {type:error}事件，不返回500"""
        from fastapi.testclient import TestClient
        from unittest.mock import MagicMock, AsyncMock, patch

        from app.main import app
        from app.dependencies import get_current_user
        from app.models.user import User
        from app.database import get_db
        from sqlalchemy import create_engine
        from sqlalchemy.orm import sessionmaker
        from app.database import Base

        engine = create_engine(
            "sqlite:///./test_sse_error.db",
            connect_args={"check_same_thread": False},
        )
        TestingSessionLocal = sessionmaker(
            autocommit=False, autoflush=False, bind=engine
        )
        Base.metadata.create_all(bind=engine)
        db = TestingSessionLocal()

        from app.services.auth_service import create_user
        admin_user = create_user(db, "admin_sse", "pass123", role="admin")

        async def _override_get_current_user():
            u = db.query(User).filter(User.id == admin_user.id).first()
            return u

        def _override_get_db():
            try:
                yield db
            finally:
                pass

        app.dependency_overrides[get_current_user] = _override_get_current_user
        app.dependency_overrides[get_db] = _override_get_db

        call_count = {"n": 0}

        async def _mock_run(*args, **kwargs):
            yield {"type": "thought", "step": 1, "content": "思考中"}
            call_count["n"] += 1
            raise RuntimeError("Mock LLM crash")

        class _FakeExec:
            def __init__(self):
                self.context = MagicMock()

            async def run(self, *a, **kw):
                async for x in _mock_run():
                    yield x

        try:
            with TestClient(app) as client:
                with patch("app.api.chat._create_executor") as mock_create:
                    fake_exec = _FakeExec()
                    mock_create.return_value = fake_exec
                    with client.stream(
                        "GET",
                        "/api/chat/stream?message=hello&token=fake",
                    ) as resp:
                        assert resp.status_code == 200, (
                            f"SSE返回非200: {resp.status_code}"
                        )
                        chunks = []
                        for line in resp.iter_lines():
                            if line:
                                chunks.append(line)
                        body_text = "\n".join(chunks)
                        has_err = (
                            '"type": "error"' in body_text
                            or '"type":"error"' in body_text
                        )
                        assert has_err, (
                            f"SSE body中没有 type:error 事件\nbody:\n{body_text}"
                        )
                        assert "Mock LLM crash" in body_text, (
                            f"SSE body没有包含错误消息\nbody:\n{body_text}"
                        )
        finally:
            app.dependency_overrides.clear()
            db.close()
            Base.metadata.drop_all(bind=engine)
            try:
                os.unlink("test_sse_error.db")
            except Exception:
                pass


# ============================================================
# B3：Login.jsx 静态代码 grep（错误判断分支存在）
# ============================================================

class TestLoginJSXStaticCheck:
    def test_B3_login_error_branches_exist(self):
        """B3: Login.jsx catch分支含401/500/Network三级错误判断"""
        assert os.path.exists(FRONTEND_LOGIN_PATH), f"Login.jsx 不存在: {FRONTEND_LOGIN_PATH}"
        with open(FRONTEND_LOGIN_PATH, "r", encoding="utf-8") as f:
            content = f.read()

        # 401 / 用户名或密码错误
        has_401_branch = (
            ("401" in content and "用户名或密码错误" in content)
            or ("'用户名或密码错误'" in content)
            or ('"用户名或密码错误"' in content)
        )
        assert has_401_branch, "Login.jsx 缺少 401→用户名密码错误 的判断分支"

        # 500 / Network / 服务器失败
        has_server_branch = (
            ("500" in content and "服务器" in content)
            or ("Network" in content and "服务器" in content)
            or ("服务器连接失败" in content)
            or ("服务器错误" in content)
        )
        assert has_server_branch, "Login.jsx 缺少 500/Network→服务器失败 的判断分支"

        # else fallback → err.message 或 登录失败
        has_fallback = "登录失败" in content or "err.message" in content
        assert has_fallback, "Login.jsx 缺少 else→原message/登录失败 的兜底分支"
