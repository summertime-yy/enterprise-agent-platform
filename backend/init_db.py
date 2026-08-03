#!/usr/bin/env python3
"""初始化数据库 - 创建默认用户和测试数据"""
import sys
import os

# 确保正确的Python环境
os.environ.pop('PYTHONHOME', None)
os.environ.pop('PYTHONPATH', None)

sys.path.insert(0, os.path.dirname(__file__))

from app.database import SessionLocal, Base, engine
from app.services.auth_service import create_user
from app.models import User, Conversation, Message, Notification, Feedback  # noqa: F401
from app.models.performance import PerformanceReviewForm, MonthlyAttendance  # noqa: F401


def init_db():
    # 创建所有表
    Base.metadata.create_all(bind=engine)

    db = SessionLocal()
    try:
        # 检查是否已有admin用户
        existing = db.query(User).filter(User.username == "admin").first()
        if existing:
            print("Admin user already exists, skipping.")
            return

        # 创建默认管理员
        admin = create_user(
            db,
            username="admin",
            password="admin123",
            full_name="系统管理员",
            role="admin",
            dept_lv2=None,
        )
        print(f"Created admin user: {admin.username}")

        # 创建测试部门负责人
        leader = create_user(
            db,
            username="leader1",
            password="leader123",
            full_name="后端负责人",
            role="leader",
            dept_lv2="后端开发部",
        )
        print(f"Created leader user: {leader.username}")

        # 创建测试普通员工
        employee = create_user(
            db,
            username="employee1",
            password="employee123",
            full_name="测试员工",
            role="employee",
            dept_lv2="后端开发部",
        )
        print(f"Created employee user: {employee.username}")

        print("\nDefault users created successfully!")
        print("  admin / admin123 (管理员)")
        print("  leader1 / leader123 (部门负责人 - 后端开发部)")
        print("  employee1 / employee123 (普通员工 - 后端开发部)")

    finally:
        db.close()


if __name__ == "__main__":
    init_db()
