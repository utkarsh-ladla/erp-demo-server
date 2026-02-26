from pydantic import BaseModel, EmailStr, Field
from datetime import datetime
from typing import Optional, List, Literal
from uuid import UUID

# Valid role values
RoleType = Literal['super_admin', 'factory_manager', 'stock_manager', 'transport_manager', 'office_admin', 'telecaller', 'salesman', 'dealer']

class UserCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=100)
    email: EmailStr
    mobile: Optional[str] = Field(None, pattern=r'^\+?[1-9]\d{1,14}$')  # E.164 format
    username: Optional[str] = Field(None, min_length=3, max_length=50)
    password: str = Field(..., min_length=6)
    role: Optional[RoleType] = 'salesman'  # Default role
    dealer_code: Optional[str] = None

class UserUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=2, max_length=100)
    mobile: Optional[str] = Field(None, pattern=r'^\+?[1-9]\d{1,14}$')
    username: Optional[str] = Field(None, min_length=3, max_length=50)
    role: Optional[RoleType] = None
    dealer_code: Optional[str] = None
    is_active: Optional[bool] = None

class UserResponse(BaseModel):
    id: UUID
    name: str
    email: EmailStr
    mobile: Optional[str] = None
    username: Optional[str] = None
    role: Optional[str] = None
    is_active: bool = True
    is_verified: bool = False
    dealer_code: Optional[str] = None
    last_login: Optional[datetime] = None
    created_at: Optional[datetime] = None

class UserWithRole(BaseModel):
    """User response with role and dashboard URL"""
    id: UUID
    name: str
    email: EmailStr
    mobile: Optional[str] = None
    username: Optional[str] = None
    role: str
    dashboard_url: str
    is_active: bool = True
    is_verified: bool = False
    dealer_code: Optional[str] = None
    last_login: Optional[datetime] = None

class DealerShortResponse(BaseModel):
    id: UUID
    name: str
    dealer_code: Optional[str] = None

class PaginatedUserResponse(BaseModel):
    data: List[UserResponse]
    total: int
    page: int
    limit: int

class UserPasswordReset(BaseModel):
    new_password: str = Field(..., min_length=6, alias="password")

    class Config:
        populate_by_name = True

