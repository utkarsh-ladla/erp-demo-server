from typing import Any, Dict, List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.crud import user_crud
from app.middlewares.auth_middleware import require_role
from app.schemas.user_schema import UserResponse, UserUpdate, PaginatedUserResponse

router = APIRouter(prefix="/users", tags=["Admin User Management"])
admin_guard = require_role(["super_admin"])

@router.get("/", response_model=PaginatedUserResponse)
def admin_list_users(
    page: int = Query(1, ge=1),
    limit: int = Query(50, ge=1, le=100),
    role: Optional[str] = Query(None),
    current_user: Dict[str, Any] = Depends(admin_guard)
):
    """List all users with pagination (Admin only)."""
    return user_crud.get_all_users(page, limit, role)

@router.patch("/{user_id}", response_model=UserResponse)
def admin_update_user(
    user_id: UUID, 
    payload: UserUpdate, 
    current_user: Dict[str, Any] = Depends(admin_guard)
):
    """Update a user profile (Admin only)."""
    user = user_crud.get_user_with_role(str(user_id))
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    
    update_data = payload.dict(exclude_unset=True)
    if not update_data:
        raise HTTPException(status_code=400, detail="No update data provided")
        
    updated_user = user_crud.update_user(str(user_id), update_data)
    if not updated_user:
        raise HTTPException(status_code=500, detail="Failed to update user")
        
    return updated_user

@router.delete("/{user_id}")
def admin_deactivate_user(
    user_id: UUID,
    current_user: Dict[str, Any] = Depends(admin_guard)
):
    """Deactivate (soft delete) a user account (Admin only)."""
    user = user_crud.get_user_with_role(str(user_id))
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
        
    user_crud.delete_user(str(user_id))
    return {"message": "User deactivated successfully"}
