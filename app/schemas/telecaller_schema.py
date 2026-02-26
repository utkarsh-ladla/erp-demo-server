from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from uuid import UUID
from datetime import datetime, date, time
from enum import Enum

class LeadType(str, Enum):
    DEALER = "dealer"
    CUSTOMER = "customer"

class CallStatus(str, Enum):
    INTERESTED = "Interested"
    NOT_INTERESTED = "Not Interested"
    FOLLOWUP_REQUIRED = "Follow-up Required"
    NOT_REACHABLE = "Not Reachable"
    ORDER_CONFIRMED = "Order Confirmed"
    MEETING_SCHEDULED = "Meeting Scheduled"

class TelecallerLead(BaseModel):
    id: UUID
    name: Optional[str] = "Unknown"
    area: Optional[str] = "N/A"
    contact: Optional[str] = "No Contact"
    lead_type: LeadType
    last_status: Optional[str] = None
    last_call_at: Optional[datetime] = None
    outstanding_amount: float = 0.0
    telecaller_id: Optional[UUID] = None
    telecaller_name: Optional[str] = None
    salesman_id: Optional[UUID] = None
    salesman_name: Optional[str] = None

class CallCreate(BaseModel):
    lead_id: UUID
    lead_type: LeadType
    status: CallStatus
    remarks: str
    followup_date: Optional[date] = None
    followup_time: Optional[time] = None

class CallResponse(BaseModel):
    id: UUID
    lead_id: UUID
    lead_type: LeadType
    status: str
    remarks: str
    created_at: datetime
    lead_name: Optional[str] = None

class FollowupResponse(BaseModel):
    id: UUID
    lead_id: UUID
    lead_name: Optional[str] = "Unknown"
    followup_date: date
    followup_time: Optional[time]
    reason: Optional[str]
    is_completed: bool
    telecaller_id: Optional[UUID] = None
    telecaller_name: Optional[str] = None
    contact: Optional[str] = None
    area: Optional[str] = None
    outstanding_amount: float = 0.0

    
class FollowupCreate(BaseModel):
    lead_type: Optional[str] = "dealer"  # Defaulting to dealer for integration consistency
    lead_id: UUID
    followup_date: Optional[date] = None
    followup_time: Optional[time] = None
    reason: Optional[str] = None
    
    # Allow extra fields for flexible payload handling
    class Config:
        extra = "allow"

    def __init__(self, **data):
        # Pre-process data to map alias fields
        if 'scheduled_at' in data:
            dt_str = data.pop('scheduled_at')
            try:
                # Handle ISO format strings
                if isinstance(dt_str, str):
                    dt = datetime.fromisoformat(dt_str.replace('Z', '+00:00'))
                elif isinstance(dt_str, datetime):
                    dt = dt_str
                else:
                    dt = None
                
                if dt:
                    data['followup_date'] = dt.date()
                    data['followup_time'] = dt.time()
            except ValueError:
                pass # let pydantic validation catch invalid date if it remains None
        
        if 'notes' in data:
            data['reason'] = data.pop('notes')
            
        super().__init__(**data)


class TelecallerActivity(BaseModel):
    total_calls: int
    interested_count: int
    followups_scheduled: int
    followups_completed: int
    orders_generated: int
    conversion_rate: float

class TelecallerOrderItem(BaseModel):
    product_id: UUID
    quantity: float

class TelecallerOrderCreate(BaseModel):
    lead_id: UUID
    lead_type: LeadType = LeadType.DEALER
    products: List[TelecallerOrderItem]
    payment_mode: Optional[str] = "credit"
    remarks: Optional[str] = None
