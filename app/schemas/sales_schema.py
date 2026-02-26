from pydantic import BaseModel, Field, EmailStr, validator
from typing import Optional, List
from uuid import UUID
from datetime import date, datetime
from decimal import Decimal

# ============================================
# CUSTOMER SCHEMAS
# ============================================

class CustomerCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    area: Optional[str] = Field(None, max_length=100)
    route: Optional[str] = Field(None, max_length=100)
    contact_person: Optional[str] = Field(None, max_length=255)
    mobile: Optional[str] = Field(None, pattern=r'^\+?[1-9]\d{1,14}$')
    email: Optional[EmailStr] = None
    address: Optional[str] = None
    credit_limit: Optional[Decimal] = Field(default=0, ge=0)
    # Fields for Dealer Creation
    lead_type: Optional[str] = Field(default='customer', pattern='^(customer|dealer|shopkeeper)$')
    salesman_id: Optional[UUID] = None
    telecaller_id: Optional[UUID] = None

class CustomerUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=255)
    area: Optional[str] = None
    route: Optional[str] = None
    contact_person: Optional[str] = None
    mobile: Optional[str] = None
    email: Optional[EmailStr] = None
    address: Optional[str] = None
    credit_limit: Optional[Decimal] = Field(None, ge=0)
    outstanding_amount: Optional[Decimal] = None
    credit_status: Optional[str] = None
    is_active: Optional[bool] = None

class CustomerResponse(BaseModel):
    id: UUID
    name: str
    area: Optional[str] = None
    route: Optional[str] = None
    contact_person: Optional[str] = None
    mobile: Optional[str] = None
    email: Optional[str] = None
    address: Optional[str] = None
    credit_limit: Decimal
    outstanding_amount: Decimal
    credit_status: str
    is_active: bool
    customer_type: str = "shopkeeper"
    created_at: datetime


# ============================================
# PRODUCT SCHEMAS
# ============================================

class ProductCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    code: Optional[str] = Field(None, max_length=50)
    category: Optional[str] = Field(None, max_length=100)
    unit: str = Field(..., max_length=50)  # Formatted name like "25kg Bag"
    unit_type: str = Field(..., pattern='^(Bag|Piece|Kg|Litre)$')
    weight_value: Decimal = Field(..., ge=0)
    weight_unit: str = Field(..., pattern='^(kg|g|l|ml)$')
    price: Decimal = Field(..., gt=0)
    factory_name: Optional[str] = Field(None, max_length=255)
    stock_quantity: Optional[Decimal] = Field(default=0, ge=0)
    min_stock_level: Optional[Decimal] = Field(default=0, ge=0)

class ProductUpdate(BaseModel):
    name: Optional[str] = None
    code: Optional[str] = None
    category: Optional[str] = None
    unit: Optional[str] = None
    unit_type: Optional[str] = None
    weight_value: Optional[Decimal] = None
    weight_unit: Optional[str] = None
    price: Optional[Decimal] = Field(None, gt=0)
    factory_name: Optional[str] = None
    stock_quantity: Optional[Decimal] = Field(None, ge=0)
    min_stock_level: Optional[Decimal] = Field(None, ge=0)
    is_active: Optional[bool] = None

class ProductResponse(BaseModel):
    id: UUID
    name: str
    code: Optional[str] = None
    category: Optional[str] = None
    unit: str
    unit_type: Optional[str] = None
    weight_value: Optional[Decimal] = None
    weight_unit: Optional[str] = None
    price: Decimal
    factory_name: Optional[str] = None
    stock_quantity: Decimal
    min_stock_level: Decimal
    is_active: bool
    stock_status: Optional[str] = None  # 'in_stock', 'low_stock', 'out_of_stock'
    created_at: datetime

# ============================================
# ORDER ITEM SCHEMAS
# ============================================

class OrderItemCreate(BaseModel):
    product_id: UUID
    quantity: Decimal = Field(..., gt=0)

class OrderItemResponse(BaseModel):
    id: UUID
    product_id: UUID
    product_name: str
    quantity: Decimal
    rate: Decimal
    line_total: Decimal

# ============================================
# ORDER SCHEMAS
# ============================================

class OrderCreate(BaseModel):
    customer_id: UUID
    order_type: str = Field(default='regular')
    delivery_date: Optional[date] = None
    delivery_location: Optional[str] = None
    payment_mode: str = Field(default='credit')
    payment_status: str = Field(default='unpaid')
    items: List[OrderItemCreate] = Field(..., min_length=1, alias="products")
    status: Optional[str] = Field(default='draft', alias="status")
    remarks: Optional[str] = None
    supplier_dealer_id: Optional[UUID] = None

    @validator('status', pre=True)
    def validate_status(cls, v):
        if not v:
            return 'draft'
        v = v.lower()
        if v not in ['draft', 'submitted', 'approved', 'dispatched', 'delivered', 'cancelled']:
            raise ValueError('Invalid order status')
        return v

    @validator('order_type', pre=True)
    def validate_order_type(cls, v):
        if not v:
            return 'regular'
        v = v.lower()
        if v not in ['regular', 'sample', 'replacement', 'urgent']:
            raise ValueError('Invalid order type')
        return v

    @validator('payment_mode', pre=True)
    def validate_payment_mode(cls, v):
        if not v:
            return 'credit'
        v = v.lower()
        if v not in ['credit', 'cash', 'upi', 'bank_transfer']:
            raise ValueError('Invalid payment mode')
        return v
    
    @validator('payment_status', pre=True)
    def validate_payment_status(cls, v):
        if not v:
            return 'unpaid'
        v = v.lower()
        if v not in ['unpaid', 'partial', 'paid']:
            raise ValueError('Invalid payment status')
        return v
    
    class Config:
        validate_by_name = True

class OrderUpdate(BaseModel):
    customer_id: Optional[UUID] = None
    order_type: Optional[str] = None
    delivery_date: Optional[date] = None
    delivery_location: Optional[str] = None
    payment_mode: Optional[str] = None
    payment_status: Optional[str] = None
    items: Optional[List[OrderItemCreate]] = Field(None, alias="products")
    status: Optional[str] = Field(None, alias="status")
    remarks: Optional[str] = None
    supplier_dealer_id: Optional[UUID] = None

    @validator('status', pre=True)
    def validate_status(cls, v):
        if v is None: return None
        v = v.lower()
        if v not in ['draft', 'submitted', 'approved', 'dispatched', 'delivered', 'cancelled']:
            raise ValueError('Invalid order status')
        return v

    @validator('order_type', pre=True)
    def validate_order_type(cls, v):
        if v is None: return None
        v = v.lower()
        if v not in ['regular', 'sample', 'replacement', 'urgent']:
            raise ValueError('Invalid order type')
        return v

    @validator('payment_mode', pre=True)
    def validate_payment_mode(cls, v):
        if v is None: return None
        v = v.lower()
        if v not in ['credit', 'cash', 'upi', 'bank_transfer']:
            raise ValueError('Invalid payment mode')
        return v

    @validator('payment_status', pre=True)
    def validate_payment_status(cls, v):
        if v is None: return None
        v = v.lower()
        if v not in ['unpaid', 'partial', 'paid']:
            raise ValueError('Invalid payment status')
        return v

    class Config:
        validate_by_name = True

class OrderStatusUpdate(BaseModel):
    order_status: str = Field(..., pattern='^(draft|submitted|approved|dispatched|delivered|cancelled)$')

class OrderResponse(BaseModel):
    id: UUID
    order_number: str
    customer: CustomerResponse
    salesman: dict  # {id, name}
    order_type: str
    delivery_date: Optional[date] = None
    delivery_location: Optional[str] = None
    payment_mode: str
    payment_status: str
    order_status: str
    total_amount: Decimal
    items: List[OrderItemResponse]
    remarks: Optional[str] = None
    created_at: datetime
    approved_by: Optional[UUID] = None
    approved_at: Optional[datetime] = None
    dispatched_at: Optional[datetime] = None
    delivered_at: Optional[datetime] = None
    supplier_dealer_id: Optional[UUID] = None
    supplier_dealer: Optional[dict] = None # {id, name}

class OrderListItem(BaseModel):
    id: UUID
    order_number: str
    customer_name: str
    salesman_name: str
    order_type: str
    order_status: str
    payment_status: str
    total_amount: Decimal
    created_at: datetime
    customer_type: Optional[str] = "shopkeeper"
