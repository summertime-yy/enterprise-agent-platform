import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app.database import Base, get_db
from app.main import app
from app.services.auth_service import create_user
from app.models import User, Conversation, Message, Notification, Feedback  # noqa: F401

TEST_DB_URL = "sqlite:///./test_auth.db"


@pytest.fixture
def db_session():
    engine = create_engine(TEST_DB_URL, connect_args={"check_same_thread": False})
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)
    db = TestingSessionLocal()
    # 创建测试用户
    create_user(db, "admin", "admin123", role="admin")
    create_user(db, "testuser", "test123", role="employee", dept_lv2="后端开发部")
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


def test_login_success(client):
    response = client.post("/api/auth/login", json={"username": "admin", "password": "admin123"})
    assert response.status_code == 200
    data = response.json()
    assert "access_token" in data
    assert data["user"]["username"] == "admin"
    assert data["user"]["role"] == "admin"


def test_login_wrong_password(client):
    response = client.post("/api/auth/login", json={"username": "admin", "password": "wrong"})
    assert response.status_code == 401


def test_get_me(client):
    login_resp = client.post("/api/auth/login", json={"username": "testuser", "password": "test123"})
    token = login_resp.json()["access_token"]
    response = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 200
    assert response.json()["username"] == "testuser"


def test_admin_create_user(client):
    login_resp = client.post("/api/auth/login", json={"username": "admin", "password": "admin123"})
    token = login_resp.json()["access_token"]
    response = client.post(
        "/api/auth/admin/users",
        json={"username": "newuser", "password": "newpass123", "role": "leader", "dept_lv2": "前端开发部"},
        headers={"Authorization": f"Bearer {token}"}
    )
    assert response.status_code == 200
    assert response.json()["role"] == "leader"


def test_employee_cannot_create_user(client):
    login_resp = client.post("/api/auth/login", json={"username": "testuser", "password": "test123"})
    token = login_resp.json()["access_token"]
    response = client.post(
        "/api/auth/admin/users",
        json={"username": "hacker", "password": "hack123", "role": "admin"},
        headers={"Authorization": f"Bearer {token}"}
    )
    assert response.status_code == 403
