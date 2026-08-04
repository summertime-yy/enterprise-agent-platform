"""绩效 MVP 两张 SQLAlchemy Model（v0.2）。

PerformanceReviewForm：效力评价表；MonthlyAttendance：月度考勤表。
均继承 app.database.Base，含 UniqueConstraint。
"""
from sqlalchemy import Column, Integer, String, Float, DateTime, Text, UniqueConstraint
from ..database import Base


class PerformanceReviewForm(Base):
    __tablename__ = "performance_review_forms"

    id = Column(Integer, primary_key=True)
    user_id = Column(String(20), nullable=False, index=True)       # FK: employees.user_id
    year = Column(Integer, nullable=False, index=True)             # 2025
    quarter = Column(String(2), nullable=False, index=True)        # Q1/Q2/Q3/Q4
    task_completion_rate = Column(Float, nullable=False)           # 0.0 ~ 1.0
    difficulty_coef = Column(Float, nullable=False)                # 0.8 ~ 1.1
    quality_efficiency_coef = Column(Float, nullable=False)        # 0.8 ~ 1.1
    extra_task_score = Column(Float, nullable=False)               # 0 ~ 20 硬封顶
    reviewer_id = Column(String(20))                               # 主管(填写人) user_id
    status = Column(String(20), default="effective")               # draft/submitted/effective
    evaluated_at = Column(DateTime)
    evaluation_exceed = Column(Text)          # 超额完成
    evaluation_cross_project = Column(Text)   # 跨项目协作
    evaluation_fill_in = Column(Text)         # 补位
    evaluation_tough_battle = Column(Text)    # 攻坚

    __table_args__ = (
        UniqueConstraint("user_id", "year", "quarter", name="uq_user_year_q"),
    )


class MonthlyAttendance(Base):
    __tablename__ = "monthly_attendances"

    id = Column(Integer, primary_key=True)
    user_id = Column(String(20), nullable=False, index=True)
    ym = Column(String(7), nullable=False, index=True)             # "2025-01" ~ "2025-12"
    emp_type = Column(String(20))                                  # 冗余：正式/外包/实习
    dept_lv1 = Column(String(50))                                  # 冗余
    dept_lv2 = Column(String(50))                                  # 冗余
    work_hours_avg_day = Column(Float, nullable=False, default=8.0)  # 当月日平均工时
    absence_count = Column(Integer, default=0)                     # 旷工天数
    absence_hours = Column(Float, default=0.0)
    late_count = Column(Integer, default=0)                        # 迟到次数
    late_minutes = Column(Integer, default=0)
    early_leave_count = Column(Integer, default=0)                 # 早退次数
    missing_clock_count = Column(Integer, default=0)               # 缺卡次数
    makeup_clock_count = Column(Integer, default=0)                # 补卡次数

    __table_args__ = (
        UniqueConstraint("user_id", "ym", name="uq_user_ym"),
    )
