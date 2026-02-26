from pydantic import BaseModel, Field, validator
from typing import Optional, List
from uuid import UUID
from datetime import date as dt_date, datetime
from decimal import Decimal

# ============================================
# MACHINE SCHEMAS
# ============================================

class MachineCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    code: Optional[str] = Field(None, max_length=50)
    status: str = Field(default='active', pattern='^(active|inactive|maintenance)$')

class MachineUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=255)
    code: Optional[str] = Field(None, max_length=50)
    status: Optional[str] = Field(None, pattern='^(active|inactive|maintenance)$')

class MachineResponse(BaseModel):
    id: UUID
    name: str
    code: Optional[str] = None
    status: str
    total_production: Decimal
    created_at: datetime
    updated_at: datetime

# ============================================
# PRODUCTION ENTRY SCHEMAS
# ============================================

class ProductionEntryCreate(BaseModel):
    date: dt_date
    shift: Optional[str] = Field(None, pattern='^(morning|evening|night)$')
    product_id: UUID
    quantity: Decimal = Field(..., ge=0)
    unit: Optional[str] = None
    remarks: Optional[str] = None
    batch_number: Optional[str] = None

class ProductionEntryUpdate(BaseModel):
    quantity: Optional[Decimal] = Field(None, ge=0)
    unit: Optional[str] = None
    remarks: Optional[str] = None
    shift: Optional[str] = Field(None, pattern='^(morning|evening|night)$')

class ProductionEntryResponse(BaseModel):
    id: UUID
    date: dt_date
    shift: Optional[str] = None
    product_id: UUID
    product_name: Optional[str] = None
    quantity: Decimal
    unit: Optional[str] = None
    batch_number: Optional[str] = None
    remarks: Optional[str] = None
    created_by: Optional[UUID] = None
    created_at: datetime
    updated_at: datetime

# ============================================
# MACHINE PRODUCTION SCHEMAS
# ============================================

class MachineProductionCreate(BaseModel):
    machine_id: UUID
    product_id: UUID
    date: dt_date
    shift: Optional[str] = Field(None, pattern='^(morning|evening|night)$')
    quantity: Decimal = Field(..., ge=0)

class MachineProductionUpdate(BaseModel):
    machine_id: Optional[UUID] = None
    product_id: Optional[UUID] = None
    date: dt_date | None = Field(default=None)
    shift: Optional[str] = Field(None, pattern='^(morning|evening|night)$')
    quantity: Optional[Decimal] = Field(None, ge=0)

class MachineProductionResponse(BaseModel):
    id: UUID
    machine_id: UUID
    machine_name: Optional[str] = None
    product_id: UUID
    product_name: Optional[str] = None
    date: dt_date
    shift: Optional[str] = None
    quantity: Decimal
    created_at: datetime

# ============================================
# LABOUR ATTENDANCE SCHEMAS
# ============================================

class LabourAttendanceCreate(BaseModel):
    date: dt_date
    labour_name: str = Field(..., min_length=1, max_length=255)
    labour_count: int = Field(default=1, ge=1)
    attendance_status: str = Field(default='present', pattern='^(present|absent|half_day)$')
    output_quantity: Optional[Decimal] = Field(None, ge=0)

class LabourAttendanceUpdate(BaseModel):
    date: dt_date | None = Field(default=None)
    labour_name: Optional[str] = Field(None, min_length=1, max_length=255)
    labour_count: Optional[int] = Field(None, ge=1)
    attendance_status: Optional[str] = Field(None, pattern='^(present|absent|half_day)$')
    output_quantity: Optional[Decimal] = Field(None, ge=0)

class LabourAttendanceResponse(BaseModel):
    id: UUID
    date: dt_date
    labour_name: str
    labour_count: int
    attendance_status: str
    output_quantity: Optional[Decimal] = None
    created_at: datetime

# ============================================
# BATCH SCHEMAS
# ============================================

class BatchResponse(BaseModel):
    id: UUID
    batch_number: str
    production_entry_id: Optional[UUID]
    product_id: UUID
    product_name: Optional[str] = None
    production_date: dt_date
    quantity: Decimal
    status: str
    created_at: datetime
    updated_at: datetime

# ============================================
# BILL OF MATERIALS (BOM) SCHEMAS
# ============================================

class BOMItemCreate(BaseModel):
    raw_material_id: UUID
    quantity: Decimal = Field(..., gt=0) # Qty needed for 1 unit of finished product
    unit: Optional[str] = None

class BOMCreate(BaseModel):
    finished_product_id: UUID
    items: List[BOMItemCreate]

class BOMItemResponse(BaseModel):
    id: UUID
    finished_product_id: UUID
    raw_material_id: UUID
    raw_material_name: Optional[str] = None
    quantity: Decimal
    unit: Optional[str] = None
