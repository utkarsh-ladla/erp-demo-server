from pydantic import BaseModel, Field, EmailStr
from uuid import UUID
from datetime import datetime
from typing import Optional

class CustomerCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    email: EmailStr
    phone: str = Field(..., min_length=10, max_length=15)

class CustomerResponse(BaseModel):
    id: UUID
    customer_id: Optional[str] = None
    name: str
    email: Optional[EmailStr] = None
    phone: Optional[str] = None
    mobile: Optional[str] = None
    area: Optional[str] = None
    route: Optional[str] = None
    contact_person: Optional[str] = None
    address: Optional[str] = None
    total_orders: int = 0
    balance_due: float = 0.0
    outstanding_amount: float = 0.0
    credit_limit: float = 0.0
    credit_status: str = "ok"
    customer_type: str = "shopkeeper"
    created_at: datetime

