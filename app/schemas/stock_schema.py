from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any, Union
from datetime import date, datetime
import uuid

# Locations Schema
class LocationCreate(BaseModel):
    name: str = Field(..., max_length=255)
    type: str = Field(..., max_length=50, pattern="^(factory|godown|dealer|warehouse|shop)$")
    address: Optional[str] = None
    contact_person: Optional[str] = Field(None, max_length=255)
    contact_number: Optional[str] = Field(None, max_length=50)

class LocationResponse(LocationCreate):
    id: uuid.UUID
    is_active: bool
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True

# Transactions Schema
class TransactionCreate(BaseModel):
    type: str = Field(..., pattern="^(inward|outward)$")
    product_id: Union[uuid.UUID, str]
    quantity: float = Field(..., gt=0)
    source_location_id: Optional[uuid.UUID] = None
    destination_location_id: Optional[uuid.UUID] = None
    date: date
    reason: Optional[str] = None
    reference_id: Optional[str] = None

class TransferCreate(BaseModel):
    type: str = "transfer"
    product_id: uuid.UUID
    quantity: float = Field(..., gt=0)
    source_location_id: uuid.UUID
    destination_location_id: uuid.UUID
    date: date
    reason: Optional[str] = None

class TransactionResponse(BaseModel):
    id: uuid.UUID
    date: date
    type: str
    product_id: uuid.UUID
    product_name: Optional[str] = None
    source_location_id: Optional[uuid.UUID] = None
    source_location_name: Optional[str] = None
    destination_location_id: Optional[uuid.UUID] = None
    destination_location_name: Optional[str] = None
    quantity: float
    balance: Optional[float] = None
    reason: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True

class StockLedgerResponse(BaseModel):
    id: uuid.UUID
    date: date
    type: str
    product_name: str
    location_name: str
    in_quantity: Optional[float] = None
    out_quantity: Optional[float] = None
    balance: Optional[float] = None # Running balance logic might be complex in SQL, for now just the transaction balance or omit

class StockSummaryResponse(BaseModel):
    product_id: uuid.UUID
    product_name: str
    quantity: float
    price: float
    min_stock_level: float

class AlertResponse(BaseModel):
    product_id: uuid.UUID
    product_name: str
    quantity: float
    min_stock_level: float

class LocationInventoryResponse(BaseModel):
    product_id: uuid.UUID
    product_name: str
    quantity: float
    unit: Optional[str] = None
    price: Optional[float] = None
    value: Optional[float] = None # quantity * price
