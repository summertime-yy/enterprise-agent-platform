from sqlalchemy.orm import Session
from typing import List, Optional
from datetime import datetime

from ..models.feedback import Feedback
from ..models.user import User


def create_feedback(
    db: Session,
    user_id: int,
    rating: str,
    message_id: Optional[int] = None,
    conversation_id: Optional[int] = None,
    category: Optional[str] = None,
    comment: Optional[str] = None,
) -> Feedback:
    feedback = Feedback(
        user_id=user_id,
        message_id=message_id,
        conversation_id=conversation_id,
        rating=rating,
        category=category,
        comment=comment,
        status="pending",
    )
    db.add(feedback)
    db.commit()
    db.refresh(feedback)
    return feedback


def get_feedback_by_id(db: Session, feedback_id: int) -> Optional[Feedback]:
    return db.query(Feedback).filter(Feedback.id == feedback_id).first()


def list_my_feedbacks(
    db: Session,
    user_id: int,
    rating: Optional[str] = None,
    skip: int = 0,
    limit: int = 50,
) -> List[Feedback]:
    query = db.query(Feedback).filter(Feedback.user_id == user_id)
    if rating:
        query = query.filter(Feedback.rating == rating)
    return query.order_by(Feedback.created_at.desc()).offset(skip).limit(limit).all()


def list_all_feedbacks(
    db: Session,
    rating: Optional[str] = None,
    status: Optional[str] = None,
    category: Optional[str] = None,
    skip: int = 0,
    limit: int = 50,
) -> List[Feedback]:
    query = db.query(Feedback)
    if rating:
        query = query.filter(Feedback.rating == rating)
    if status:
        query = query.filter(Feedback.status == status)
    if category:
        query = query.filter(Feedback.category == category)
    return query.order_by(Feedback.created_at.desc()).offset(skip).limit(limit).all()


def count_all_feedbacks(
    db: Session,
    rating: Optional[str] = None,
    status: Optional[str] = None,
    category: Optional[str] = None,
) -> int:
    query = db.query(Feedback)
    if rating:
        query = query.filter(Feedback.rating == rating)
    if status:
        query = query.filter(Feedback.status == status)
    if category:
        query = query.filter(Feedback.category == category)
    return query.count()


def update_feedback_status(
    db: Session,
    feedback_id: int,
    status: str,
) -> Optional[Feedback]:
    feedback = get_feedback_by_id(db, feedback_id)
    if not feedback:
        return None
    feedback.status = status
    db.commit()
    db.refresh(feedback)
    return feedback


def delete_feedback(db: Session, feedback_id: int, user_id: int, is_admin: bool = False) -> bool:
    feedback = get_feedback_by_id(db, feedback_id)
    if not feedback:
        return False
    if not is_admin and feedback.user_id != user_id:
        return False
    db.delete(feedback)
    db.commit()
    return True


def get_feedback_stats(db: Session) -> dict:
    total = db.query(Feedback).count()
    thumbs_up = db.query(Feedback).filter(Feedback.rating == "thumbs_up").count()
    thumbs_down = db.query(Feedback).filter(Feedback.rating == "thumbs_down").count()
    pending = db.query(Feedback).filter(Feedback.status == "pending").count()
    resolved = db.query(Feedback).filter(Feedback.status == "resolved").count()
    return {
        "total": total,
        "thumbs_up": thumbs_up,
        "thumbs_down": thumbs_down,
        "pending": pending,
        "resolved": resolved,
    }
