from fastapi import APIRouter, HTTPException, status, Request, Depends, Header
from app.core.security import (
    verify_password, create_access_token, create_session, 
    invalidate_session, decode_token
)
from app.schemas.auth_schema import (
    LoginRequest, Token, PasswordResetRequest, 
    PasswordResetVerify, SessionResponse
)
from app.schemas.user_schema import UserCreate, UserWithRole
from app.crud.user_crud import (
    get_user_by_identifier, create_user, update_last_login,
    increment_failed_login, is_account_locked, get_user_with_role,
    update_user_password
)
from app.crud.session_crud import get_user_sessions, invalidate_session_by_id
from app.crud.login_activity_crud import log_login_attempt
from app.services.otp_service import OTPService
from app.core import config
from app.core.security import invalidate_all_user_sessions
from datetime import timedelta
from typing import Optional

router = APIRouter(
    prefix="/auth",
    tags=["Auth"]
)

@router.get("/roles")
def get_all_roles():
    """
    Get all available roles
    Returns list of valid role values for user registration
    """
    from app.core.permissions import get_all_roles
    return {"roles": get_all_roles()}


def get_client_info(request: Request):
    """Extract client IP and user agent from request"""
    # Get IP address (handle proxy headers)
    ip_address = request.client.host if request.client else None
    if forwarded_for := request.headers.get("X-Forwarded-For"):
        ip_address = forwarded_for.split(",")[0].strip()
    
    user_agent = request.headers.get("User-Agent", "Unknown")
    
    return ip_address, user_agent

@router.post("/register", status_code=status.HTTP_201_CREATED)
def register(user: UserCreate):
    """Register a new user"""
    # Check if user already exists
    existing_user = get_user_by_identifier(user.email)
    
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email already registered"
        )
    
    # Check mobile if provided
    if user.mobile:
        existing_mobile = get_user_by_identifier(user.mobile)
        if existing_mobile:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Mobile number already registered"
            )
    
    # Check username if provided
    if user.username:
        existing_username = get_user_by_identifier(user.username)
        if existing_username:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Username already taken"
            )
    
    new_user = create_user(user)
    
    if not new_user:
        raise HTTPException(status_code=500, detail="Failed to create user")
        
    return {"message": "User created successfully", "user": new_user}

@router.post("/login", response_model=Token)
def login(login_data: LoginRequest, request: Request):
    """
    Login with email, mobile number, or username
    Returns JWT token with user info and role-based dashboard URL
    """
    ip_address, user_agent = get_client_info(request)
    
    # Find user by identifier (email, mobile, or username)
    user = get_user_by_identifier(login_data.identifier)
    
    if not user:
        # Log failed attempt (user not found)
        log_login_attempt(
            user_id=None,
            identifier=login_data.identifier,
            status='failed',
            ip_address=ip_address,
            user_agent=user_agent,
            failure_reason='user_not_found'
        )
        
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    # Check if account is locked
    if is_account_locked(user):
        log_login_attempt(
            user_id=str(user['id']),
            identifier=login_data.identifier,
            status='locked',
            ip_address=ip_address,
            user_agent=user_agent,
            failure_reason='account_locked'
        )
        
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Account is locked due to too many failed login attempts. Please try again later or reset your password.",
        )
    
    # Verify password
    if not verify_password(login_data.password, user['hashed_password']):
        # Increment failed login attempts
        failed_attempts = increment_failed_login(str(user['id']))
        
        log_login_attempt(
            user_id=str(user['id']),
            identifier=login_data.identifier,
            status='failed',
            ip_address=ip_address,
            user_agent=user_agent,
            failure_reason='invalid_password'
        )
        
        # Check if account is now locked
        if failed_attempts >= config.MAX_LOGIN_ATTEMPTS:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Account locked due to {config.MAX_LOGIN_ATTEMPTS} failed login attempts. Please reset your password.",
            )
        
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    # Check if user is active
    if not user.get('is_active', True):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is deactivated. Please contact administrator.",
        )
    
    # Get dashboard URL for role
    from app.core.permissions import get_dashboard_url, get_role_display_name
    
    user_role = user.get('role', 'salesman')
    dashboard_url = get_dashboard_url(user_role)
    role_display_name = get_role_display_name(user_role)
    
    # Create JWT token
    access_token_expires = timedelta(minutes=config.ACCESS_TOKEN_EXPIRE_MINUTES)
    token_data = {
        "sub": user['email'],
        "user_id": str(user['id']),
        "role": user_role
    }
    
    access_token = create_access_token(
        data=token_data, 
        expires_delta=access_token_expires
    )
    
    # Create session
    session = create_session(
        user_id=str(user['id']),
        token=access_token,
        ip_address=ip_address,
        user_agent=user_agent
    )
    
    # Update last login timestamp
    update_last_login(str(user['id']))
    
    # Log successful login
    log_login_attempt(
        user_id=str(user['id']),
        identifier=login_data.identifier,
        status='success',
        ip_address=ip_address,
        user_agent=user_agent
    )
    
    # Prepare user response
    
    user_response = UserWithRole(
        id=user['id'],
        name=user['name'],
        email=user['email'],
        mobile=user.get('mobile'),
        username=user.get('username'),
        role=user_role,
        dashboard_url=dashboard_url,
        is_active=user.get('is_active', True),
        is_verified=user.get('is_verified', False),
        dealer_code=user.get('dealer_code'),
        last_login=user.get('last_login')
    )
    
    return {
        "access_token": access_token, 
        "token_type": "bearer",
        "user": user_response,
        "dashboard_url": dashboard_url
    }

@router.post("/logout")
def logout(authorization: Optional[str] = Header(None)):
    """
    Logout user and invalidate session
    """
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated"
        )
    
    token = authorization.replace("Bearer ", "")
    
    # Invalidate session
    invalidate_session(token)
    
    return {"message": "Logged out successfully"}

@router.post("/password-reset/request")
def request_password_reset(reset_request: PasswordResetRequest, request: Request):
    """
    Request password reset - sends OTP to email or mobile
    """
    ip_address, user_agent = get_client_info(request)
    
    # Find user
    user = get_user_by_identifier(reset_request.identifier)
    
    if not user:
        # Don't reveal if user exists or not (security best practice)
        return {
            "message": "If an account exists with this identifier, a password reset code has been sent.",
            "delivery_method": reset_request.delivery_method
        }
    
    # Generate OTP
    otp_data = OTPService.create_reset_token(
        user_id=str(user['id']),
        delivery_method=reset_request.delivery_method
    )
    
    if not otp_data:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to generate reset code"
        )
    
    # Send OTP
    if reset_request.delivery_method == 'email':
        OTPService.send_otp_email(
            email=user['email'],
            otp=otp_data['token'],
            user_name=user['name']
        )
    elif reset_request.delivery_method == 'sms':
        if not user.get('mobile'):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="No mobile number registered for this account"
            )
        OTPService.send_otp_sms(
            mobile=user['mobile'],
            otp=otp_data['token']
        )
    
    return {
        "message": "Password reset code has been sent.",
        "delivery_method": reset_request.delivery_method,
        "expires_in_minutes": config.OTP_EXPIRY_MINUTES
    }

@router.post("/password-reset/verify")
def verify_password_reset(reset_verify: PasswordResetVerify, request: Request):
    """
    Verify OTP and reset password
    """
    ip_address, user_agent = get_client_info(request)
    
    # Verify OTP
    verification_result = OTPService.verify_token(
        identifier=reset_verify.identifier,
        token=reset_verify.token
    )
    
    if not verification_result:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired reset code"
        )
    
    # Update password
    success = update_user_password(
        user_id=verification_result['user_id'],
        new_password=reset_verify.new_password
    )
    
    if not success:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to update password"
        )
    
    # Invalidate all existing sessions
    invalidate_all_user_sessions(verification_result['user_id'])
    
    return {
        "message": "Password has been reset successfully. Please login with your new password."
    }

@router.get("/sessions")
def get_sessions(authorization: Optional[str] = Header(None)):
    """
    Get all active sessions for current user
    """
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated"
        )
    
    token = authorization.replace("Bearer ", "")
    
    # Decode token to get user_id
    payload = decode_token(token)
    if not payload:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token"
        )
    
    user_id = payload.get('user_id')
    if not user_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token payload"
        )
    
    # Get user sessions
    sessions = get_user_sessions(user_id, active_only=True)
    
    # Format response
    from app.core.security import hash_token
    current_token_hash = hash_token(token)
    
    session_responses = []
    for session in sessions:
        session_responses.append(SessionResponse(
            id=session['id'],
            ip_address=session.get('ip_address'),
            user_agent=session.get('user_agent'),
            created_at=str(session['created_at']),
            expires_at=str(session['expires_at']),
            is_current=(session.get('token_hash') == current_token_hash)
        ))
    
    return {"sessions": session_responses}

@router.delete("/sessions/{session_id}")
def revoke_session(session_id: str, authorization: Optional[str] = Header(None)):
    """
    Revoke a specific session
    """
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated"
        )
    
    token = authorization.replace("Bearer ", "")
    
    # Decode token to verify user
    payload = decode_token(token)
    if not payload:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token"
        )
    
    # Revoke session
    invalidate_session_by_id(session_id)
    
    return {"message": "Session revoked successfully"}

