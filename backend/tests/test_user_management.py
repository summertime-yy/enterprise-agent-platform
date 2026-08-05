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

TEST_DB_URL = "sqlite:///./test_user_management.db"


@pytest.fixture
def db_session():
    engine = create_engine(TEST_DB_URL, connect_args={"check_same_thread": False})
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)
    db = TestingSessionLocal()
    create_user(db, "admin", "admin123", role="admin")
    create_user(db, "employee1", "emp123", role="employee", dept_lv2="后端开发部", full_name="员工一")
    create_user(db, "leader1", "lead123", role="leader", dept_lv2="前端开发部", full_name="组长一")
    create_user(db, "employee2", "emp234", role="employee", dept_lv2="后端开发部", full_name="员工二")
    create_user(db, "employee3", "emp345", role="employee", dept_lv2="产品部", full_name="员工三")
    yield db
    db.close()
    if os.path.exists("./test_user_management.db"):
        os.remove("./test_user_management.db")


@pytest.fixture
def client(db_session):
    def override_get_db():
        yield db_session
    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


def get_token(client, username, password):
    resp = client.post("/api/auth/login", json={"username": username, "password": password})
    return resp.json()["access_token"]


def get_user_id_by_name(db_session, username):
    user = db_session.query(User).filter(User.username == username).first()
    return user.id if user else None


def test_get_user_admin(client, db_session):
    token = get_token(client, "admin", "admin123")
    uid = get_user_id_by_name(db_session, "employee1")
    resp = client.get(f"/api/auth/admin/users/{uid}", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 200
    data = resp.json()
    assert data["username"] == "employee1"
    assert data["full_name"] == "员工一"
    assert data["role"] == "employee"
    assert "hashed_password" not in data


def test_get_user_not_found(client):
    token = get_token(client, "admin", "admin123")
    resp = client.get("/api/auth/admin/users/99999", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 404


def test_get_user_forbidden(client, db_session):
    token = get_token(client, "employee1", "emp123")
    uid = get_user_id_by_name(db_session, "employee2")
    resp = client.get(f"/api/auth/admin/users/{uid}", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 403


def test_update_user_fields(client, db_session):
    token = get_token(client, "admin", "admin123")
    uid = get_user_id_by_name(db_session, "employee1")
    resp = client.patch(
        f"/api/auth/admin/users/{uid}",
        json={"full_name": "员工一修改版", "role": "leader", "dept_lv2": "测试部", "is_active": True},
        headers={"Authorization": f"Bearer {token}"}
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["full_name"] == "员工一修改版"
    assert data["role"] == "leader"
    assert data["dept_lv2"] == "测试部"


def test_update_user_invalid_role_400(client, db_session):
    token = get_token(client, "admin", "admin123")
    uid = get_user_id_by_name(db_session, "employee1")
    resp = client.patch(
        f"/api/auth/admin/users/{uid}",
        json={"role": "super_admin"},
        headers={"Authorization": f"Bearer {token}"}
    )
    assert resp.status_code == 400


def test_update_user_forbidden(client, db_session):
    token = get_token(client, "employee1", "emp123")
    uid = get_user_id_by_name(db_session, "employee2")
    resp = client.patch(
        f"/api/auth/admin/users/{uid}",
        json={"full_name": "hack"},
        headers={"Authorization": f"Bearer {token}"}
    )
    assert resp.status_code == 403


def test_delete_user_soft_is_active_false(client, db_session):
    token = get_token(client, "admin", "admin123")
    uid = get_user_id_by_name(db_session, "employee1")
    resp = client.delete(f"/api/auth/admin/users/{uid}", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 200
    user = db_session.query(User).filter(User.id == uid).first()
    assert user is not None
    assert user.is_active is False


def test_delete_self_400(client, db_session):
    token = get_token(client, "admin", "admin123")
    admin_id = get_user_id_by_name(db_session, "admin")
    resp = client.delete(f"/api/auth/admin/users/{admin_id}", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 400
    admin = db_session.query(User).filter(User.id == admin_id).first()
    assert admin is not None
    assert admin.is_active is True


def test_delete_forbidden(client, db_session):
    token = get_token(client, "employee1", "emp123")
    uid = get_user_id_by_name(db_session, "employee2")
    resp = client.delete(f"/api/auth/admin/users/{uid}", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 403


def test_reset_password_new_login_success(client, db_session):
    token = get_token(client, "admin", "admin123")
    uid = get_user_id_by_name(db_session, "employee1")
    resp = client.post(
        f"/api/auth/admin/users/{uid}/reset-password",
        json={"new_password": "newpass123"},
        headers={"Authorization": f"Bearer {token}"}
    )
    assert resp.status_code == 200
    login_resp = client.post("/api/auth/login", json={"username": "employee1", "password": "newpass123"})
    assert login_resp.status_code == 200
    assert "access_token" in login_resp.json()


def test_reset_old_password_fail(client, db_session):
    token = get_token(client, "admin", "admin123")
    uid = get_user_id_by_name(db_session, "employee1")
    client.post(
        f"/api/auth/admin/users/{uid}/reset-password",
        json={"new_password": "newpass123"},
        headers={"Authorization": f"Bearer {token}"}
    )
    login_resp = client.post("/api/auth/login", json={"username": "employee1", "password": "emp123"})
    assert login_resp.status_code == 401


def test_reset_forbidden(client, db_session):
    token = get_token(client, "employee1", "emp123")
    uid = get_user_id_by_name(db_session, "employee2")
    resp = client.post(
        f"/api/auth/admin/users/{uid}/reset-password",
        json={"new_password": "hack123"},
        headers={"Authorization": f"Bearer {token}"}
    )
    assert resp.status_code == 403


def test_list_pagination_page1_size2(client, db_session):
    token = get_token(client, "admin", "admin123")
    resp = client.get(
        "/api/auth/admin/users?page=1&page_size=2",
        headers={"Authorization": f"Bearer {token}"}
    )
    assert resp.status_code == 200
    data = resp.json()
    assert "items" in data
    assert "total" in data
    assert "page" in data
    assert "page_size" in data
    assert len(data["items"]) == 2
    assert data["page"] == 1
    assert data["page_size"] == 2
    assert data["total"] >= 5


def test_list_search_keyword(client, db_session):
    token = get_token(client, "admin", "admin123")
    resp = client.get(
        "/api/auth/admin/users?search=员工",
        headers={"Authorization": f"Bearer {token}"}
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] >= 3
    usernames = [u["username"] for u in data["items"]]
    assert "employee1" in usernames or "employee2" in usernames


def test_list_role_filter(client, db_session):
    token = get_token(client, "admin", "admin123")
    resp = client.get(
        "/api/auth/admin/users?role=employee",
        headers={"Authorization": f"Bearer {token}"}
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] >= 3
    for u in data["items"]:
        assert u["role"] == "employee"


def test_list_dept_filter(client, db_session):
    token = get_token(client, "admin", "admin123")
    resp = client.get(
        "/api/auth/admin/users?dept=后端开发部",
        headers={"Authorization": f"Bearer {token}"}
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] >= 2
    for u in data["items"]:
        assert u["dept_lv2"] == "后端开发部"


def test_all_5_api_forbidden_by_employee(client, db_session):
    token = get_token(client, "employee1", "emp123")
    uid = get_user_id_by_name(db_session, "employee2")
    headers = {"Authorization": f"Bearer {token}"}

    r1 = client.get(f"/api/auth/admin/users/{uid}", headers=headers)
    assert r1.status_code == 403

    r2 = client.patch(f"/api/auth/admin/users/{uid}", json={"full_name": "x"}, headers=headers)
    assert r2.status_code == 403

    r3 = client.delete(f"/api/auth/admin/users/{uid}", headers=headers)
    assert r3.status_code == 403

    r4 = client.post(f"/api/auth/admin/users/{uid}/reset-password", json={"new_password": "x12345"}, headers=headers)
    assert r4.status_code == 403

    r5 = client.get("/api/auth/admin/users?page=1&page_size=10", headers=headers)
    assert r5.status_code == 403


def test_inactive_user_cannot_login(client, db_session):
    token = get_token(client, "admin", "admin123")
    uid = get_user_id_by_name(db_session, "employee2")
    client.patch(
        f"/api/auth/admin/users/{uid}",
        json={"is_active": False},
        headers={"Authorization": f"Bearer {token}"}
    )
    db_session.expire_all()
    login_resp = client.post("/api/auth/login", json={"username": "employee2", "password": "emp234"})
    assert login_resp.status_code == 401
