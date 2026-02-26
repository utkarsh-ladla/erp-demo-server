from fastapi import APIRouter, HTTPException, status, Depends, Query
from app.schemas.production_schema import (
    MachineCreate, MachineUpdate, MachineResponse,
    ProductionEntryCreate, ProductionEntryResponse,
    MachineProductionCreate, MachineProductionUpdate, MachineProductionResponse,
    LabourAttendanceCreate, LabourAttendanceUpdate, LabourAttendanceResponse,
    BOMCreate, BOMItemResponse, BatchResponse
)
from app.crud.production_crud import (
    create_machine, get_all_machines, update_machine, get_machine_by_id,
    create_production_entry, get_production_entries, update_production_entry, get_production_entry_by_id, delete_production_entry,
    add_machine_production, get_machine_production, update_machine_production, delete_machine_production,
    add_labour_attendance, get_labour_attendance, get_labour_attendance_by_id, delete_labour_attendance, update_labour_attendance,
    create_bom, get_bom_by_product_id, get_batches,
    get_production_reports
)
from app.middlewares.auth_middleware import (
    get_current_user, require_role
)
from typing import List, Optional, Dict, Any
from datetime import date, datetime

router = APIRouter(
    prefix="/production",
    tags=["Production"]
)

def parse_date(date_str: Optional[str]) -> Optional[date]:
    if not date_str:
        return None
    try:
        return datetime.strptime(date_str, "%Y-%m-%d").date()
    except ValueError:
        pass # If format is wrong, try to let pydantic handle it or just return None? 
        # Actually validation is better.
        raise HTTPException(status_code=422, detail="Invalid date format. Use YYYY-MM-DD")
    return None

# ============================================
# MACHINE ENDPOINTS
# ============================================

@router.post("/machines", response_model=MachineResponse)
def create_machine_endpoint(
    machine: MachineCreate,
    current_user: Dict[str, Any] = Depends(require_role(['super_admin', 'factory_manager']))
):
    """
    Create a new machine
    """
    try:
        result = create_machine(machine)
        if not result:
            raise HTTPException(status_code=500, detail="Failed to create machine")
        return result
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@router.get("/machines", response_model=List[MachineResponse])
def list_machines(
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """
    List all machines
    """
    return get_all_machines()

@router.put("/machines/{machine_id}", response_model=MachineResponse)
def update_machine_endpoint(
    machine_id: str,
    machine: MachineUpdate,
    current_user: Dict[str, Any] = Depends(require_role(['super_admin', 'factory_manager']))
):
    """
    Update machine details
    """
    try:
        result = update_machine(machine_id, machine)
        if not result:
            raise HTTPException(status_code=404, detail="Machine not found")
        return result
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

# ============================================
# PRODUCTION ENTRY ENDPOINTS
# ============================================

@router.post("/entries", response_model=ProductionEntryResponse)
def create_production_entry_endpoint(
    entry: ProductionEntryCreate,
    current_user: Dict[str, Any] = Depends(require_role(['super_admin', 'factory_manager', 'stock_manager']))
):
    """
    Create a production entry.
    This will:
    1. Generate a batch number
    2. Add finished goods to stock
    3. Deduct raw materials from stock based on BOM
    """
    try:
        result = create_production_entry(entry, str(current_user['id']))
        if not result:
             raise HTTPException(status_code=500, detail="Failed to create production entry")
        return result
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        print(f"Error creating production entry: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/entries", response_model=List[ProductionEntryResponse])
def list_production_entries(
    date_from: Optional[str] = Query(None),
    date_to: Optional[str] = Query(None),
    shift: Optional[str] = Query(None),
    product_id: Optional[str] = Query(None),
    unit: Optional[str] = Query(None),
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """
    List production entries with filters
    """
    dt_from = parse_date(date_from)
    dt_to = parse_date(date_to)
    return get_production_entries(dt_from, dt_to, shift, product_id, unit)

@router.put("/entries/{entry_id}", response_model=ProductionEntryResponse)
def update_production_entry_endpoint(
    entry_id: str,
    entry: ProductionEntryCreate,
    current_user: Dict[str, Any] = Depends(require_role(['super_admin', 'factory_manager', 'stock_manager']))
):
    """
    Update production entry.
    Restricted to same-date edits.
    """
    try:
        # Check current entry date
        # Note: We should ideally have get_production_entry_by_id exposed or use the crud directly.
        # It is imported.
        existing = get_production_entry_by_id(entry_id)
        if not existing:
             raise HTTPException(status_code=404, detail="Entry not found")
             
        # Date Validation: Allow edit only if created today (or date matches today)
        # Using server date for safety
        if existing['date'].strftime('%Y-%m-%d') != date.today().strftime('%Y-%m-%d'):
            # Allow super admin to override? For now, stick to rule.
            raise HTTPException(status_code=400, detail="Cannot edit past production entries")

        result = update_production_entry(entry_id, entry, str(current_user['id']))
        if not result:
             raise HTTPException(status_code=500, detail="Failed to update production entry")
        return result
    except HTTPException as he:
        raise he
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        print(f"Error updating production entry: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.delete("/entries/{entry_id}")
def delete_production_entry_endpoint(
    entry_id: str,
    current_user: Dict[str, Any] = Depends(require_role(['super_admin', 'factory_manager']))
):
    """
    Delete production entry and reverse stock
    """
    if not delete_production_entry(entry_id):
        raise HTTPException(status_code=404, detail="Entry not found")
    return {"message": "Production entry deleted and stock reversed"}

# ============================================
# MACHINE PRODUCTION ENDPOINTS
# ============================================

@router.post("/machines/production", response_model=MachineProductionCreate) # Using Create model as response temporarily if response model issues exist
def add_machine_production_endpoint(
    data: MachineProductionCreate,
    current_user: Dict[str, Any] = Depends(require_role(['super_admin', 'factory_manager']))
):
    """
    Record production for a specific machine
    """
    try:
        result = add_machine_production(data)
        if not result:
            raise HTTPException(status_code=500, detail="Failed to record machine production")
        return result
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))
    
@router.put("/machines/production/{production_id}", response_model=MachineProductionResponse)
def update_machine_production_endpoint(
    production_id: str,
    data: MachineProductionUpdate,
    current_user: Dict[str, Any] = Depends(require_role(['super_admin', 'factory_manager']))
):
    """
    Update a machine production record
    """
    try:
        result = update_machine_production(production_id, data)
        if not result:
            raise HTTPException(status_code=404, detail="Production record not found")
        return result
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))
    
@router.get("/machines/production", response_model=List[MachineProductionResponse])
def get_machine_production_endpoint(
    machine_id: Optional[str] = Query(None),
    date_from: Optional[str] = Query(None),
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """
    Get machine production history
    """
    return get_machine_production(machine_id, parse_date(date_from))

@router.delete("/machines/production/{production_id}")
def delete_machine_production_endpoint(
    production_id: str,
    current_user: Dict[str, Any] = Depends(require_role(['super_admin', 'factory_manager']))
):
    """
    Delete machine production record
    """
    if not delete_machine_production(production_id):
        raise HTTPException(status_code=404, detail="Production record not found")
    return {"message": "Machine production record deleted"}

# ============================================
# LABOUR ENDPOINTS
# ============================================

@router.post("/labour/attendance", response_model=LabourAttendanceResponse)
def add_labour_attendance_endpoint(
    data: LabourAttendanceCreate,
    current_user: Dict[str, Any] = Depends(require_role(['super_admin', 'factory_manager']))
):
    """
    Record labour attendance
    """
    try:
        result = add_labour_attendance(data)
        if not result:
            raise HTTPException(status_code=500, detail="Failed to record attendance")
        return result
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@router.get("/labour/attendance", response_model=List[LabourAttendanceResponse])
def get_labour_attendance_endpoint(
    date_from: Optional[str] = Query(None),
    date_to: Optional[str] = Query(None),
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """
    Get labour attendance history
    """
    return get_labour_attendance(parse_date(date_from), parse_date(date_to))

@router.get("/labour/attendance/{attendance_id}", response_model=LabourAttendanceResponse)
def get_labour_attendance_detail(
    attendance_id: str,
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """
    Get specific labour attendance record
    """
    result = get_labour_attendance_by_id(attendance_id)
    if not result:
        raise HTTPException(status_code=404, detail="Attendance record not found")
    return result

@router.delete("/labour/attendance/{attendance_id}")
def delete_labour_attendance_endpoint(
    attendance_id: str,
    current_user: Dict[str, Any] = Depends(require_role(['super_admin', 'factory_manager']))
):
    """
    Delete labour attendance record
    """
    if not delete_labour_attendance(attendance_id):
        raise HTTPException(status_code=404, detail="Attendance record not found")
    return {"message": "Labour attendance record deleted"}

@router.put("/labour/attendance/{attendance_id}", response_model=LabourAttendanceResponse)
def update_labour_attendance_endpoint(
    attendance_id: str,
    data: LabourAttendanceUpdate,
    current_user: Dict[str, Any] = Depends(require_role(['super_admin', 'factory_manager']))
):
    """
    Update labour attendance record
    """
    result = update_labour_attendance(attendance_id, data)
    if not result:
        raise HTTPException(status_code=404, detail="Attendance record not found")
    return result

# ============================================
# BOM ENDPOINTS
# ============================================

@router.post("/bom", response_model=Dict[str, Any])
def create_bom_endpoint(
    bom: BOMCreate,
    current_user: Dict[str, Any] = Depends(require_role(['super_admin', 'factory_manager']))
):
    """
    Create or update Bill of Materials for a product
    """
    try:
        return create_bom(bom)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/bom/{product_id}", response_model=List[BOMItemResponse])
def get_bom_endpoint(
    product_id: str,
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """
    Get BOM for a finished product
    """
    return get_bom_by_product_id(product_id)

# ============================================
# BATCH ENDPOINTS
# ============================================

@router.get("/batches", response_model=List[BatchResponse])
def list_batches(
    product_id: Optional[str] = Query(None),
    status: Optional[str] = Query(None),
    date_from: Optional[str] = Query(None),
    date_to: Optional[str] = Query(None),
    search: Optional[str] = Query(None),
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """
    List all generated batches with search and date filters
    """
    dt_from = parse_date(date_from)
    dt_to = parse_date(date_to)
    return get_batches(product_id, status, dt_from, dt_to, search)

# ============================================
# REPORT ENDPOINTS
# ============================================

@router.get("/reports", response_model=List[Dict[str, Any]])
def get_production_reports_endpoint(
    report_type: str = Query(..., description="Type of report: date_wise, product_wise, machine_wise, shift_wise"),
    date_from: Optional[str] = Query(None),
    date_to: Optional[str] = Query(None),
    product_id: Optional[str] = Query(None),
    machine_id: Optional[str] = Query(None),
    shift: Optional[str] = Query(None),
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """
    Generate production reports based on type and filters.
    """
    try:
        dt_from = parse_date(date_from)
        dt_to = parse_date(date_to)
        
        return get_production_reports(
            report_type,
            dt_from,
            dt_to,
            product_id,
            machine_id,
            shift
        )
    except Exception as e:
        print(f"Error generating report: {e}")
        raise HTTPException(status_code=500, detail=str(e))
