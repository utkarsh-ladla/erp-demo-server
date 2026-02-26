from datetime import date
from app.core.database import execute_query
from app.schemas.transport_schema import (
    VehicleCreate, VehicleUpdate, 
    TripCreate, TripUpdate, TripStatusUpdate,
    ExpenseCreate
)
from typing import Optional, Dict, Any, List
import uuid

# ============================================
# 1. VEHICLE MASTER CRUD
# ============================================

def create_vehicle(vehicle: VehicleCreate) -> Optional[Dict[str, Any]]:
    query = """
    INSERT INTO vehicles (vehicle_number, driver_name, vehicle_type, status)
    VALUES (%s, %s, %s, %s)
    RETURNING *
    """
    result = execute_query(query, (
        vehicle.vehicle_number,
        vehicle.driver_name,
        vehicle.vehicle_type,
        vehicle.status
    ))
    return result[0] if result else None

def get_all_vehicles() -> List[Dict[str, Any]]:
    query = "SELECT * FROM vehicles WHERE is_active = TRUE ORDER BY created_at DESC"
    result = execute_query(query)
    return result if result else []

def get_vehicle_by_id(vehicle_id: str) -> Optional[Dict[str, Any]]:
    query = "SELECT * FROM vehicles WHERE id = %s"
    result = execute_query(query, (vehicle_id,))
    return result[0] if result else None

def update_vehicle(vehicle_id: str, vehicle: VehicleUpdate) -> Optional[Dict[str, Any]]:
    update_fields = []
    params = []
    if vehicle.driver_name is not None:
        update_fields.append("driver_name = %s")
        params.append(vehicle.driver_name)
    if vehicle.vehicle_type is not None:
        update_fields.append("vehicle_type = %s")
        params.append(vehicle.vehicle_type)
    if vehicle.status is not None:
        update_fields.append("status = %s")
        params.append(vehicle.status)
    
    if not update_fields:
        return get_vehicle_by_id(vehicle_id)
        
    params.append(vehicle_id)
    query = f"UPDATE vehicles SET {', '.join(update_fields)}, updated_at = CURRENT_TIMESTAMP WHERE id = %s RETURNING *"
    result = execute_query(query, tuple(params))
    return result[0] if result else None

def delete_vehicle(vehicle_id: str) -> bool:
    query = "UPDATE vehicles SET is_active = FALSE, status = 'inactive' WHERE id = %s"
    execute_query(query, (vehicle_id,))
    return True

# ============================================
# 2. TRIP ENTRY & TRACKING CRUD
# ============================================

def create_trip(trip: TripCreate, user_id: str) -> Optional[Dict[str, Any]]:
    # Generate trip number
    cur = execute_query("SELECT nextval('trip_number_seq')")
    seq_val = cur[0]['nextval'] if cur else 1
    trip_number = f"TRP-{seq_val:04d}"
    
    query = """
    INSERT INTO trips (
        trip_number, vehicle_id, from_location, to_location, 
        order_number, quantity_loaded, dispatch_date, status, created_by
    )
    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
    RETURNING *
    """
    result = execute_query(query, (
        trip_number,
        str(trip.vehicle_id),
        trip.from_location,
        trip.to_location,
        trip.order_number,
        trip.quantity_loaded,
        trip.dispatch_date,
        trip.status,
        user_id
    ))
    return result[0] if result else None

def get_all_trips(date_from: Optional[date] = None, status: Optional[str] = None) -> List[Dict[str, Any]]:
    query = """
    SELECT t.*, v.vehicle_number, v.driver_name 
    FROM trips t
    JOIN vehicles v ON t.vehicle_id = v.id
    WHERE 1=1
    """
    params = []
    if date_from:
        query += " AND t.dispatch_date >= %s"
        params.append(date_from)
    if status:
        query += " AND t.status = %s"
        params.append(status)
        
    query += " ORDER BY t.created_at DESC"
    result = execute_query(query, tuple(params))
    return result if result else []

def get_trip_by_id(trip_id: str) -> Optional[Dict[str, Any]]:
    query = """
    SELECT t.*, v.vehicle_number, v.driver_name 
    FROM trips t
    JOIN vehicles v ON t.vehicle_id = v.id
    WHERE t.id = %s
    """
    result = execute_query(query, (trip_id,))
    return result[0] if result else None

def update_trip(trip_id: str, trip: TripUpdate) -> Optional[Dict[str, Any]]:
    update_fields = []
    params = []
    # Simplified update logic for brevity
    attrs = ['vehicle_id', 'from_location', 'to_location', 'order_number', 'quantity_loaded', 'dispatch_date', 'delivery_date', 'status']
    for attr in attrs:
        val = getattr(trip, attr, None)
        if val is not None:
            update_fields.append(f"{attr} = %s")
            params.append(str(val) if isinstance(val, uuid.UUID) else val)
            
    if not update_fields:
        return get_trip_by_id(trip_id)
        
    params.append(trip_id)
    query = f"UPDATE trips SET {', '.join(update_fields)}, updated_at = CURRENT_TIMESTAMP WHERE id = %s RETURNING *"
    result = execute_query(query, tuple(params))
    return result[0] if result else None

def update_trip_status(trip_id: str, status_update: TripStatusUpdate) -> Optional[Dict[str, Any]]:
    query = "UPDATE trips SET status = %s, delivery_date = %s, updated_at = CURRENT_TIMESTAMP WHERE id = %s RETURNING *"
    result = execute_query(query, (status_update.status, status_update.delivery_date, trip_id))
    return result[0] if result else None

def delete_trip(trip_id: str) -> bool:
    """Delete trip and its expenses (cascade)"""
    # Check if trip exists
    trip = get_trip_by_id(trip_id)
    if not trip:
        return False
        
    # Hard delete trip (expenses will be deleted via ON DELETE CASCADE)
    query = "DELETE FROM trips WHERE id = %s"
    execute_query(query, (trip_id,))
    return True

# ============================================
# 3. EXPENSE MANAGEMENT CRUD
# ============================================

def create_expense(expense: ExpenseCreate, user_id: str) -> Optional[Dict[str, Any]]:
    query = """
    INSERT INTO trip_expenses (trip_id, expense_type, amount, date, remarks, created_by)
    VALUES (%s, %s, %s, %s, %s, %s)
    RETURNING *
    """
    result = execute_query(query, (
        str(expense.trip_id),
        expense.expense_type,
        expense.amount,
        expense.date,
        expense.remarks,
        user_id
    ))
    return result[0] if result else None

def get_expenses_by_trip(trip_id: Optional[str] = None) -> List[Dict[str, Any]]:
    if trip_id:
        query = "SELECT * FROM trip_expenses WHERE trip_id = %s ORDER BY date DESC"
        result = execute_query(query, (trip_id,))
    else:
        query = "SELECT * FROM trip_expenses ORDER BY date DESC"
        result = execute_query(query)
    return result if result else []

def delete_expense(expense_id: str) -> bool:
    query = "DELETE FROM trip_expenses WHERE id = %s"
    execute_query(query, (expense_id,))
    return True

# ============================================
# 4. REPORTS CRUD
# ============================================

def get_expense_report() -> List[Dict[str, Any]]:
    query = """
    SELECT t.id as trip_id, t.trip_number, e.expense_type, SUM(e.amount) as total_amount
    FROM trips t
    JOIN trip_expenses e ON t.id = e.trip_id
    GROUP BY t.id, t.trip_number, e.expense_type
    ORDER BY t.trip_number, e.expense_type
    """
    result = execute_query(query)
    return result if result else []

def get_vehicle_cost_report() -> List[Dict[str, Any]]:
    query = """
    SELECT v.id as vehicle_id, v.vehicle_number, SUM(e.amount) as total_expenses, COUNT(DISTINCT t.id) as trip_count
    FROM vehicles v
    LEFT JOIN trips t ON v.id = t.vehicle_id
    LEFT JOIN trip_expenses e ON t.id = e.trip_id
    WHERE v.is_active = TRUE
    GROUP BY v.id, v.vehicle_number
    ORDER BY total_expenses DESC NULLS LAST
    """
    result = execute_query(query)
    # Ensure count is int and sum is float
    if result:
        for r in result:
            r['total_expenses'] = float(r['total_expenses']) if r['total_expenses'] else 0.0
            r['trip_count'] = int(r['trip_count'])
    return result if result else []
