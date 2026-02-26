from pydantic import BaseModel
from typing import Dict, Any, Optional
from uuid import UUID
from datetime import datetime

class WidgetCreate(BaseModel):
    name: str
    type: str
    config: Dict[str, Any]
    position: Optional[int] = 0

class WidgetUpdate(BaseModel):
    name: Optional[str] = None
    type: Optional[str] = None
    config: Optional[Dict[str, Any]] = None
    position: Optional[int] = None
    is_active: Optional[bool] = None

class WidgetResponse(BaseModel):
    id: UUID
    name: str
    type: str
    config: Dict[str, Any]
    position: int
    is_active: bool
    created_by: Optional[UUID]
    created_at: datetime
    updated_at: Optional[datetime]
