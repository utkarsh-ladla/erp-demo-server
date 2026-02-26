from datetime import date, datetime
from enum import Enum
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, Field


class DealerOrderStatus(str, Enum):
    draft = "Draft"
    pending = "Pending"
    approved = "Approved"
    dispatched = "Dispatched"
    delivered = "Delivered"
    cancelled = "Cancelled"


class PaymentMode(str, Enum):
    cash = "Cash"
    upi = "UPI"
    bank = "Bank"


class PaymentEntryStatus(str, Enum):
    pending = "Pending"
    approved = "Approved"
    rejected = "Rejected"


class DealerMeResponse(BaseModel):
    id: UUID
    name: str
    email: str
    role: str
    dealer_code: Optional[str] = None


class DealerProductResponse(BaseModel):
    id: UUID
    name: str
    code: Optional[str]
    category: Optional[str]
    unit: Optional[str]
    price: float


class DealerOrderCreate(BaseModel):
    productId: UUID
    quantity: float = Field(..., gt=0)


class AdminDealerOrderCreate(DealerOrderCreate):
    dealer_code: str


class DealerOrderResponse(BaseModel):
    id: UUID
    orderNumber: str
    dealerCode: str
    dealerName: Optional[str] = None
    dealerAddress: Optional[str] = None
    dealerMobile: Optional[str] = None
    productId: UUID
    productName: str
    quantity: float
    unitPrice: float
    totalAmount: float
    status: DealerOrderStatus
    created_at: datetime


class OutstandingSummaryResponse(BaseModel):
    currentOutstanding: float
    lastPayment: Optional[dict] = None


class DealerPaymentEntryCreate(BaseModel):
    amount: float = Field(..., gt=0)
    mode: PaymentMode
    referenceNo: Optional[str] = Field(None, max_length=100)


class DealerPaymentEntryResponse(BaseModel):
    id: UUID
    amount: float
    mode: PaymentMode
    referenceNo: Optional[str]
    status: PaymentEntryStatus
    created_at: datetime


class AdminPaymentStatusUpdate(BaseModel):
    status: PaymentEntryStatus


class AdminDealerOrderStatusUpdate(BaseModel):
    status: DealerOrderStatus


class SchemeType(str, Enum):
    quantity = "Quantity"
    discount = "Discount"
    target = "Target"


class DealerSchemeCreate(BaseModel):
    title: str
    details: Optional[str] = None
    validFrom: date
    validTo: date
    scheme_type: SchemeType = SchemeType.quantity
    product_id: Optional[UUID] = None
    min_quantity: Optional[float] = None
    free_quantity: Optional[float] = None
    min_order_value: Optional[float] = None
    discount_percentage: Optional[float] = None
    target_quantity: Optional[float] = None
    reward_incentive: Optional[float] = None
    is_active: bool = True


class DealerSchemeResponse(BaseModel):
    id: UUID
    title: str
    details: Optional[str]
    validFrom: date
    validTo: date
    scheme_type: SchemeType
    product_id: Optional[UUID] = None
    productName: Optional[str] = None
    min_quantity: Optional[float] = None
    free_quantity: Optional[float] = None
    min_order_value: Optional[float] = None
    discount_percentage: Optional[float] = None
    target_quantity: Optional[float] = None
    reward_incentive: Optional[float] = None
    is_active: bool
    created_at: datetime

