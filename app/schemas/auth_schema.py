from pydantic import BaseModel, EmailStr, Field
from typing import Optional
from uuid import UUID
from app.schemas.user_schema import UserWithRole

class LoginRequest(BaseModel):
    """Login with email, mobile, or username"""
    identifier: str = Field(..., description="Email, mobile number, or username")
    password: str = Field(..., min_length=6)

class Token(BaseModel):
    access_token: str
    token_type: str
    user: UserWithRole
    dashboard_url: str

class PasswordResetRequest(BaseModel):
    """Request password reset via email or mobile"""
    identifier: str = Field(..., description="Email or mobile number")
    delivery_method: Optional[str] = Field('email', description="'email' or 'sms'")

class PasswordResetVerify(BaseModel):
    """Verify OTP and reset password"""
    token: str = Field(..., min_length=6, max_length=6, description="6-digit OTP")
    identifier: str = Field(..., description="Email or mobile used for reset request")
    new_password: str = Field(..., min_length=6)

class SessionResponse(BaseModel):
    """Active session information"""
    id: UUID
    ip_address: Optional[str]
    user_agent: Optional[str]
    created_at: str
    expires_at: str
    is_current: bool = False

