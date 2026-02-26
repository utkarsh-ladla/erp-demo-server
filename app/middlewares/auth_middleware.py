from fastapi import Depends, HTTPException, status, Header
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from typing import Optional, List
from app.core.security import decode_token, verify_session
from app.crud.user_crud import get_user_with_role
from app.core.permissions import VALID_ROLES

security = HTTPBearer()

async def get_current_user(
    authorization: Optional[str] = Header(None)
):
    """
    Dependency to get current authenticated user
    Validates JWT token and active session
    """
    token = None
    if authorization and authorization.startswith("Bearer "):
        token = authorization.replace("Bearer ", "")
    
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    return verify_and_get_user(token)

def verify_and_get_user(token: str):
    # Decode JWT token
    payload = decode_token(token)
    if not payload:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    # Verify session is still active
    session = verify_session(token)
    if not session:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session expired or invalid",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    # Get user
    user_id = payload.get('user_id')
    if not user_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token payload"
        )
    
    user = get_user_with_role(user_id)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found"
        )
    
    # Check if user is active
    if not user.get('is_active', True):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is deactivated"
        )
    
    return user

async def get_current_user_mediamode(
    authorization: Optional[str] = Header(None),
    token: Optional[str] = None
):
    """
    Special dependency for media files, allows token in query params.
    """
    final_token = token
    if not final_token and authorization and authorization.startswith("Bearer "):
        final_token = authorization.replace("Bearer ", "")
    
    if not final_token:
        raise HTTPException(status_code=401, detail="Authentication required")
        
    return verify_and_get_user(final_token)

def require_role(allowed_roles: List[str]):
    """
    Dependency factory to restrict access by role
    """
    async def role_checker(current_user = Depends(get_current_user)):
        user_role = current_user.get('role')
        
        if user_role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Access denied. Required roles: {', '.join(allowed_roles)}"
            )
        
        return current_user
    
    return role_checker

def require_role_mediamode(allowed_roles: List[str]):
    """
    Dependency factory for media files with role check.
    """
    async def role_checker(current_user = Depends(get_current_user_mediamode)):
        user_role = current_user.get('role')
        if user_role not in allowed_roles:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied")
        return current_user
    return role_checker

# Convenience dependencies for common roles
require_super_admin = require_role(['super_admin'])
require_admin = require_role(['super_admin', 'office_admin'])
require_manager = require_role(['super_admin', 'factory_manager', 'stock_manager', 'transport_manager'])

require_admin_mediamode = require_role_mediamode(['super_admin', 'office_admin'])
