from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any, Union
from datetime import date, datetime
import uuid
from enum import Enum

# Enums for validation
class VehicleType(str, Enum):
    TRUCK = "Truck"
    TEMPO = "Tempo"
    PICKUP = "Pickup"

class VehicleStatus(str, Enum):
    ACTIVE = "active"
    INACTIVE = "inactive"

class TripStatus(str, Enum):
    CREATED = "created"
    IN_TRANSIT = "in_transit"
    DELIVERED = "delivered"
    CANCELLED = "cancelled"

class ExpenseType(str, Enum):
    FUEL = "Fuel"
    TOLL = "Toll"
    LOADING = "Loading"
    UNLOADING = "Unloading"
    OTHER = "Other"

# Vehicle Master
class VehicleBase(BaseModel):
    vehicle_number: str = Field(..., max_length=50)
    driver_name: Optional[str] = Field(None, max_length=255)
    vehicle_type: VehicleType
    status: VehicleStatus = VehicleStatus.ACTIVE

class VehicleCreate(VehicleBase):
    pass

class VehicleUpdate(BaseModel):
    driver_name: Optional[str] = None
    vehicle_type: Optional[VehicleType] = None
    status: Optional[VehicleStatus] = None

class VehicleResponse(VehicleBase):
    id: uuid.UUID
    is_active: bool
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True

# Trip Entry & Tracking
class TripBase(BaseModel):
    vehicle_id: uuid.UUID
    from_location: str
    to_location: str
    order_number: Optional[str] = None
    quantity_loaded: Optional[float] = None
    dispatch_date: date
    delivery_date: Optional[date] = None
    status: TripStatus = TripStatus.CREATED

class TripCreate(TripBase):
    pass

class TripUpdate(BaseModel):
    vehicle_id: Optional[uuid.UUID] = None
    from_location: Optional[str] = None
    to_location: Optional[str] = None
    order_number: Optional[str] = None
    quantity_loaded: Optional[float] = None
    dispatch_date: Optional[date] = None
    delivery_date: Optional[date] = None
    status: Optional[TripStatus] = None

class TripStatusUpdate(BaseModel):
    status: TripStatus
    delivery_date: Optional[date] = None

class TripResponse(TripBase):
    id: uuid.UUID
    trip_number: str
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True

# Expense Management
class ExpenseBase(BaseModel):
    trip_id: uuid.UUID
    expense_type: ExpenseType
    amount: float = Field(..., gt=0)
    date: date
    remarks: Optional[str] = None

class ExpenseCreate(ExpenseBase):
    pass

class ExpenseResponse(ExpenseBase):
    id: uuid.UUID
    created_at: datetime

    class Config:
        from_attributes = True

# Reports
class TripExpenseReport(BaseModel):
    trip_id: uuid.UUID
    trip_number: str
    expense_type: str
    total_amount: float

class VehicleCostReport(BaseModel):
    vehicle_id: uuid.UUID
    vehicle_number: str
    total_expenses: float
    trip_count: int
