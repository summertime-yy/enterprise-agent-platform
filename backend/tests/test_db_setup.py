import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.database import Base
from app.models import User, Conversation, Message, Notification, Feedback  # noqa: F401

TEST_DB_URL = "sqlite:///./test.db"


def test_create_tables():
    engine = create_engine(TEST_DB_URL, connect_args={"check_same_thread": False})
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)
    db = TestingSessionLocal()
    # 验证所有表都创建成功
    from sqlalchemy import inspect
    inspector = inspect(engine)
    tables = inspector.get_table_names()
    assert "users" in tables
    assert "conversations" in tables
    assert "messages" in tables
    assert "notifications" in tables
    assert "feedbacks" in tables
    db.close()
    Base.metadata.drop_all(bind=engine)
