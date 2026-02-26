from fastapi import APIRouter, Depends, HTTPException, Query, status
from typing import List, Optional
from app.middlewares.auth_middleware import require_admin, require_super_admin
from app.schemas.user_schema import UserResponse, UserUpdate, PaginatedUserResponse, UserPasswordReset
from app.crud.user_crud import get_all_users, get_user_with_role, update_user, delete_user, update_user_password

router = APIRouter(
    prefix="/users",
    tags=["Users"]
)

@router.get("/", response_model=PaginatedUserResponse)
def list_users_endpoint(
    page: int = Query(1, ge=1),
    limit: int = Query(50, ge=1, le=100),
    role: Optional[str] = Query(None),
    current_user = Depends(require_admin)
):
    """List all users (Admin only)"""
    return get_all_users(page, limit, role)

@router.patch("/{user_id}", response_model=UserResponse)
def update_user_endpoint(
    user_id: str,
    payload: UserUpdate,
    current_user = Depends(require_admin)
):
    """Update user details including dealer_code, role, is_active (Admin only)"""
    update_data = payload.dict(exclude_unset=True)
    if not update_data:
        raise HTTPException(status_code=400, detail="No fields provided for update")
    
    result = update_user(user_id, update_data)
    if not result:
        raise HTTPException(status_code=404, detail="User not found")
    return result

@router.delete("/{user_id}")
def deactivate_user_endpoint(
    user_id: str,
    current_user = Depends(require_super_admin)
):
    """Deactivate user account (Super Admin only)"""
    result = delete_user(user_id)
    if not result:
        raise HTTPException(status_code=404, detail="User not found")
    return {"message": "User deactivated successfully"}
@router.post("/{user_id}/reset-password")
def reset_user_password_endpoint(
    user_id: str,
    payload: UserPasswordReset,
    current_user = Depends(require_admin)
):
    """Reset user password (Admin only)"""
    success = update_user_password(user_id, payload.new_password)
    if not success:
        raise HTTPException(status_code=404, detail="User not found")
    return {"message": "Password reset successfully"}
