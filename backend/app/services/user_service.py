from sqlalchemy.orm import Session
from sqlalchemy import or_
from typing import Optional, Tuple, List
from ..models.user import User
from ..services.auth_service import hash_password

VALID_ROLES = {"admin", "leader", "employee"}


def get_user_by_id(db: Session, user_id: int) -> Optional[User]:
    return db.query(User).filter(User.id == user_id).first()


def update_user(
    db: Session,
    user_id: int,
    full_name: Optional[str] = None,
    role: Optional[str] = None,
    dept_lv2: Optional[str] = None,
    is_active: Optional[bool] = None,
    current_admin_id: Optional[int] = None
) -> User:
    if role is not None and role not in VALID_ROLES:
        raise ValueError(f"Invalid role: {role}. Must be one of {VALID_ROLES}")

    user = get_user_by_id(db, user_id)
    if user is None:
        raise ValueError(f"User {user_id} not found")

    if current_admin_id is not None and user_id == current_admin_id and is_active is False:
        raise ValueError("Cannot delete/deactivate yourself")

    if full_name is not None:
        user.full_name = full_name
    if role is not None:
        user.role = role
    if dept_lv2 is not None:
        user.dept_lv2 = dept_lv2
    if is_active is not None:
        user.is_active = is_active

    db.commit()
    db.refresh(user)
    return user


def soft_delete_user(db: Session, user_id: int, current_admin_id: int) -> User:
    if user_id == current_admin_id:
        raise ValueError("Cannot delete/deactivate yourself")
    user = get_user_by_id(db, user_id)
    if user is None:
        raise ValueError(f"User {user_id} not found")
    user.is_active = False
    db.commit()
    db.refresh(user)
    return user


def reset_user_password(db: Session, user_id: int, new_password: str) -> User:
    if len(new_password) < 6:
        raise ValueError("Password must be at least 6 characters")
    user = get_user_by_id(db, user_id)
    if user is None:
        raise ValueError(f"User {user_id} not found")
    user.hashed_password = hash_password(new_password)
    db.commit()
    db.refresh(user)
    return user


def list_users_paginated(
    db: Session,
    search: Optional[str] = None,
    role: Optional[str] = None,
    dept: Optional[str] = None,
    page: int = 1,
    page_size: int = 20
) -> Tuple[List[User], int]:
    query = db.query(User)

    if search:
        pattern = f"%{search}%"
        query = query.filter(or_(User.username.ilike(pattern), User.full_name.ilike(pattern)))

    if role:
        query = query.filter(User.role == role)

    if dept:
        query = query.filter(User.dept_lv2 == dept)

    total = query.count()

    offset = (page - 1) * page_size
    items = query.offset(offset).limit(page_size).all()

    return items, total
