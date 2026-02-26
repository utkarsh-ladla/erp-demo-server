from fastapi import APIRouter, Depends, HTTPException, Query
from typing import List, Dict, Any, Optional
from datetime import date
from app.middlewares.auth_middleware import get_current_user
from app.schemas.transport_schema import (
    VehicleCreate, VehicleUpdate, VehicleResponse,
    TripCreate, TripUpdate, TripStatusUpdate, TripResponse,
    ExpenseCreate, ExpenseResponse,
    TripExpenseReport, VehicleCostReport
)
from app.crud.transport_crud import (
    create_vehicle, get_all_vehicles, get_vehicle_by_id, update_vehicle, delete_vehicle,
    create_trip, get_all_trips, get_trip_by_id, update_trip, update_trip_status, delete_trip,
    create_expense, get_expenses_by_trip, delete_expense,
    get_expense_report, get_vehicle_cost_report
)

router = APIRouter(prefix="/transport", tags=["Transportation & Logistics"])

# ============================================
# 1. VEHICLE MASTER
# ============================================

@router.get("/vehicles", response_model=List[VehicleResponse])
def list_vehicles(current_user: Dict[str, Any] = Depends(get_current_user)):
    return get_all_vehicles()

@router.post("/vehicles", response_model=VehicleResponse, status_code=201)
def add_vehicle(vehicle: VehicleCreate, current_user: Dict[str, Any] = Depends(get_current_user)):
    result = create_vehicle(vehicle)
    if not result:
        raise HTTPException(status_code=500, detail="Failed to create vehicle")
    return result

@router.put("/vehicles/{vehicle_id}", response_model=VehicleResponse)
def edit_vehicle(vehicle_id: str, vehicle: VehicleUpdate, current_user: Dict[str, Any] = Depends(get_current_user)):
    result = update_vehicle(vehicle_id, vehicle)
    if not result:
        raise HTTPException(status_code=404, detail="Vehicle not found")
    return result

@router.delete("/vehicles/{vehicle_id}")
def remove_vehicle(vehicle_id: str, current_user: Dict[str, Any] = Depends(get_current_user)):
    delete_vehicle(vehicle_id)
    return {"message": "Vehicle removed successfully"}

# ============================================
# 2. TRIP ENTRY & TRACKING
# ============================================

@router.get("/trips", response_model=List[TripResponse])
def list_trips(
    date_from: Optional[date] = Query(None),
    status: Optional[str] = Query(None),
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    return get_all_trips(date_from, status)

@router.post("/trips", response_model=TripResponse, status_code=201)
def create_new_trip(trip: TripCreate, current_user: Dict[str, Any] = Depends(get_current_user)):
    result = create_trip(trip, str(current_user['id']))
    if not result:
        raise HTTPException(status_code=500, detail="Failed to create trip")
    return result

@router.patch("/trips/{trip_id}/status", response_model=TripResponse)
def update_only_status(trip_id: str, status_update: TripStatusUpdate, current_user: Dict[str, Any] = Depends(get_current_user)):
    result = update_trip_status(trip_id, status_update)
    if not result:
         raise HTTPException(status_code=404, detail="Trip not found")
    return result

@router.put("/trips/{trip_id}", response_model=TripResponse)
def edit_trip(trip_id: str, trip: TripUpdate, current_user: Dict[str, Any] = Depends(get_current_user)):
    result = update_trip(trip_id, trip)
    if not result:
        raise HTTPException(status_code=404, detail="Trip not found")
    return result

@router.delete("/trips/{trip_id}")
def remove_trip(trip_id: str, current_user: Dict[str, Any] = Depends(get_current_user)):
    result = delete_trip(trip_id)
    if not result:
        raise HTTPException(status_code=404, detail="Trip not found")
    return {"message": "Trip deleted successfully"}

# ============================================
# 3. EXPENSE MANAGEMENT
# ============================================

@router.get("/expenses", response_model=List[ExpenseResponse])
def list_expenses(
    trip_id: Optional[str] = Query(None), 
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    return get_expenses_by_trip(trip_id)

@router.post("/expenses", response_model=ExpenseResponse, status_code=201)
def record_expense(expense: ExpenseCreate, current_user: Dict[str, Any] = Depends(get_current_user)):
    result = create_expense(expense, str(current_user['id']))
    if not result:
        raise HTTPException(status_code=500, detail="Failed to record expense")
    return result

@router.delete("/expenses/{expense_id}")
def remove_expense(expense_id: str, current_user: Dict[str, Any] = Depends(get_current_user)):
    delete_expense(expense_id)
    return {"message": "Expense entry removed"}

# ============================================
# 4. ANALYTICAL REPORTS
# ============================================

@router.get("/reports/expenses", response_model=List[TripExpenseReport])
def aggregate_expenses(current_user: Dict[str, Any] = Depends(get_current_user)):
    return get_expense_report()

@router.get("/reports/vehicle-costs", response_model=List[VehicleCostReport])
def vehicle_costs(current_user: Dict[str, Any] = Depends(get_current_user)):
    return get_vehicle_cost_report()
