import pytest
import io
import openpyxl
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app.database import Base, get_db
from app.main import app
from app.dependencies import get_current_user
from app.models.user import User

TEST_DB_URL = "sqlite:///./test_perf_api.db"


@pytest.fixture
def db_session():
    engine = create_engine(TEST_DB_URL, connect_args={"check_same_thread": False})
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)
    db = TestingSessionLocal()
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


def _as_user(user_obj):
    app.dependency_overrides[get_current_user] = lambda: user_obj


def test_admin_full_report_40_rows(client):
    _as_user(User(id=1, username="admin", role="admin", dept_lv2=None))
    r = client.get("/api/performance/report?year=2025&quarter=Q1")
    assert r.status_code == 200
    data = r.json()
    assert len(data["rows"]) == 40
    gd = data.get("grade_distribution", {})
    assert gd.get("A") == 8
    assert gd.get("B") == 16
    assert gd.get("C") == 12
    assert gd.get("D") == 4
    kpis = data.get("kpis", {})
    assert "total_employees" in kpis
    assert "avg_total_score" in kpis
    assert "a_rate" in kpis
    assert "d_rate" in kpis
    assert kpis["total_employees"] == 40


def test_employee_only_self_no_leak(client):
    _as_user(User(id=10, username="e10", role="employee", dept_lv2="后端开发部"))
    r = client.get("/api/performance/report?year=2025&quarter=Q1")
    assert r.status_code == 200
    data = r.json()
    assert len(data["rows"]) <= 1


def test_leader_only_own_dept(client):
    _as_user(User(id=5, username="l1", role="leader", dept_lv2="后端开发部"))
    r = client.get("/api/performance/report?year=2025&quarter=Q1")
    assert r.status_code == 200
    data = r.json()
    rows = data["rows"]
    assert len(rows) >= 2 and len(rows) <= 25
    for row in rows:
        assert row.get("dept_lv2") in (None, "后端开发部")


def test_export_headers_xlsx(client):
    _as_user(User(id=1, username="admin", role="admin", dept_lv2=None))
    r = client.get("/api/performance/export?year=2025&quarter=Q1")
    assert r.status_code == 200
    ct = r.headers.get("Content-Type", "")
    assert ct == "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    cd = r.headers.get("Content-Disposition", "")
    assert "filename*=UTF-8''" in cd
    assert ".xlsx" in cd


def test_q5_empty_result_200_ok(client):
    _as_user(User(id=1, username="admin", role="admin", dept_lv2=None))
    r = client.get("/api/performance/report?year=2025&quarter=Q5")
    assert r.status_code == 200
    data = r.json()
    assert len(data.get("rows", [])) == 0


def test_export_fhjk_are_formulas(client):
    _as_user(User(id=1, username="admin", role="admin", dept_lv2=None))
    r = client.get("/api/performance/export?year=2025&quarter=Q1")
    assert r.status_code == 200
    wb = openpyxl.load_workbook(io.BytesIO(r.content), data_only=False)
    ws = wb.active
    for rn in [3, 5, 7, 9, 11]:
        f = ws[f"F{rn}"].value
        h = ws[f"H{rn}"].value
        j = ws[f"J{rn}"].value
        k = ws[f"K{rn}"].value
        assert isinstance(f, str) and f.startswith("="), f"F{rn} not formula"
        assert f"C{rn}" not in f and "100" in f and f"D{rn}" in f and f"E{rn}" in f
        assert isinstance(h, str) and h.startswith("="), f"H{rn} not formula"
        assert f"F{rn}" in h and f"G{rn}" in h
        assert isinstance(j, str) and j.startswith("=") and "MAX" in j, f"J{rn} bad"
        assert f"I{rn}" in j
        assert isinstance(k, str) and k.startswith("="), f"K{rn} not formula"
        assert f"H{rn}" in k and f"J{rn}" in k


def test_routes_prefix_api_performance(client):
    _as_user(User(id=1, username="admin", role="admin", dept_lv2=None))
    r_good = client.get("/api/performance/report?year=2025&quarter=Q1")
    assert r_good.status_code == 200
    r_bad = client.get("/performance/report?year=2025&quarter=Q1")
    assert r_bad.status_code == 404


def test_health_and_other_routes_not_regress(client):
    h = client.get("/health")
    assert h.status_code == 200
    assert h.json().get("status") == "ok"
