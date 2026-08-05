from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from typing import List

from ..database import get_db
from ..dependencies import get_current_user
from ..models.user import User
from ..schemas.feedback import (
    FeedbackCreate,
    FeedbackUpdateStatus,
    FeedbackResponse,
    FeedbackStatsResponse,
)
from ..services import feedback_service
from ..services.chat_service import get_conversation_by_session_id

router = APIRouter(prefix="/api/feedback", tags=["feedback"])


@router.post("", response_model=FeedbackResponse)
def submit_feedback(
    req: FeedbackCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """提交反馈"""
    if req.rating not in ("thumbs_up", "thumbs_down"):
        raise HTTPException(status_code=400, detail="rating 只能是 thumbs_up 或 thumbs_down")

    if req.category and req.category not in (
        "answer_wrong", "hallucination", "irrelevant", "too_slow", "other"
    ):
        raise HTTPException(status_code=400, detail="category 不合法")

    feedback = feedback_service.create_feedback(
        db=db,
        user_id=current_user.id,
        rating=req.rating,
        message_id=req.message_id,
        conversation_id=req.conversation_id,
        category=req.category,
        comment=req.comment,
    )
    return feedback


@router.get("/mine", response_model=List[FeedbackResponse])
def get_my_feedbacks(
    rating: str = Query(None),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """获取我的反馈列表"""
    feedbacks = feedback_service.list_my_feedbacks(
        db=db,
        user_id=current_user.id,
        rating=rating,
        skip=skip,
        limit=limit,
    )
    return feedbacks


@router.get("", response_model=List[FeedbackResponse])
def get_all_feedbacks(
    rating: str = Query(None),
    status: str = Query(None),
    category: str = Query(None),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """获取所有反馈（仅管理员）"""
    if current_user.role != "admin":
        raise HTTPException(status_code=403, detail="仅管理员可查看所有反馈")

    feedbacks = feedback_service.list_all_feedbacks(
        db=db,
        rating=rating,
        status=status,
        category=category,
        skip=skip,
        limit=limit,
    )
    return feedbacks


@router.get("/stats", response_model=FeedbackStatsResponse)
def get_feedback_stats(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """获取反馈统计（仅管理员）"""
    if current_user.role != "admin":
        raise HTTPException(status_code=403, detail="仅管理员可查看统计")

    return feedback_service.get_feedback_stats(db)


@router.patch("/{feedback_id}/status", response_model=FeedbackResponse)
def update_feedback_status(
    feedback_id: int,
    req: FeedbackUpdateStatus,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """更新反馈状态（仅管理员）"""
    if current_user.role != "admin":
        raise HTTPException(status_code=403, detail="仅管理员可更新反馈状态")

    if req.status not in ("pending", "processing", "resolved"):
        raise HTTPException(status_code=400, detail="status 不合法")

    feedback = feedback_service.update_feedback_status(db, feedback_id, req.status)
    if not feedback:
        raise HTTPException(status_code=404, detail="反馈不存在")
    return feedback


@router.delete("/{feedback_id}")
def delete_feedback(
    feedback_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """删除反馈（本人或管理员）"""
    is_admin = current_user.role == "admin"
    success = feedback_service.delete_feedback(db, feedback_id, current_user.id, is_admin)
    if not success:
        raise HTTPException(status_code=404, detail="反馈不存在或无权限删除")
    return {"success": True}
