from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from datetime import timedelta
from ..database import get_db
from ..dependencies import get_current_user, get_current_admin
from ..services.auth_service import authenticate_user, create_access_token, create_user
from ..services import user_service
from ..models.user import User
from ..schemas.auth import (
    LoginRequest, TokenResponse, UserResponse, UserCreate, UserUpdate,
    ResetPasswordRequest, UserListResponse
)
from ..config import settings

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/login", response_model=TokenResponse)
def login(request: LoginRequest, db: Session = Depends(get_db)):
    user = authenticate_user(db, request.username, request.password)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
        )
    access_token_expires = timedelta(minutes=settings.access_token_expire_minutes)
    access_token = create_access_token(
        data={"sub": user.username}, expires_delta=access_token_expires
    )
    return TokenResponse(access_token=access_token, user=UserResponse.model_validate(user))


@router.get("/me", response_model=UserResponse)
def read_current_user(current_user: User = Depends(get_current_user)):
    return UserResponse.model_validate(current_user)


@router.post("/admin/users", response_model=UserResponse)
def admin_create_user(
    user_data: UserCreate,
    db: Session = Depends(get_db),
    admin: User = Depends(get_current_admin)
):
    existing = db.query(User).filter(User.username == user_data.username).first()
    if existing:
        raise HTTPException(status_code=400, detail="Username already registered")
    if user_data.role not in {"admin", "leader", "employee"}:
        raise HTTPException(status_code=400, detail=f"Invalid role: {user_data.role}")
    user = create_user(
        db,
        username=user_data.username,
        password=user_data.password,
        full_name=user_data.full_name,
        role=user_data.role,
        dept_lv2=user_data.dept_lv2,
    )
    return UserResponse.model_validate(user)


@router.get("/admin/users/{user_id}", response_model=UserResponse)
def admin_get_user(
    user_id: int,
    db: Session = Depends(get_db),
    admin: User = Depends(get_current_admin)
):
    user = user_service.get_user_by_id(db, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")
    return UserResponse.model_validate(user)


@router.patch("/admin/users/{user_id}", response_model=UserResponse)
def admin_update_user(
    user_id: int,
    user_data: UserUpdate,
    db: Session = Depends(get_db),
    admin: User = Depends(get_current_admin)
):
    try:
        user = user_service.update_user(
            db,
            user_id=user_id,
            full_name=user_data.full_name,
            role=user_data.role,
            dept_lv2=user_data.dept_lv2,
            is_active=user_data.is_active,
            current_admin_id=admin.id
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return UserResponse.model_validate(user)


@router.delete("/admin/users/{user_id}", response_model=UserResponse)
def admin_delete_user(
    user_id: int,
    db: Session = Depends(get_db),
    admin: User = Depends(get_current_admin)
):
    try:
        user = user_service.soft_delete_user(db, user_id, current_admin_id=admin.id)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return UserResponse.model_validate(user)


@router.post("/admin/users/{user_id}/reset-password")
def admin_reset_password(
    user_id: int,
    req: ResetPasswordRequest,
    db: Session = Depends(get_db),
    admin: User = Depends(get_current_admin)
):
    try:
        user_service.reset_user_password(db, user_id, req.new_password)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return {"message": "Password reset successfully"}


@router.get("/admin/users", response_model=UserListResponse)
def admin_list_users(
    search: str = Query(None),
    role: str = Query(None),
    dept: str = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    admin: User = Depends(get_current_admin)
):
    items, total = user_service.list_users_paginated(
        db, search=search, role=role, dept=dept, page=page, page_size=page_size
    )
    return UserListResponse(
        items=[UserResponse.model_validate(u) for u in items],
        total=total,
        page=page,
        page_size=page_size
    )
