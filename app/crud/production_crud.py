from app.core.database import execute_query
from app.schemas.production_schema import (
    MachineCreate, MachineUpdate,
    ProductionEntryCreate, ProductionEntryUpdate,
    LabourAttendanceCreate, LabourAttendanceUpdate, LabourAttendanceResponse,
    BOMCreate, MachineProductionCreate,
    MachineProductionUpdate
)
from app.crud.product_crud import get_product_by_id, update_product_stock
from typing import List, Dict, Any, Optional
from datetime import date, datetime

# ============================================
# MACHINE OPERATIONS
# ============================================

def create_machine(machine: MachineCreate) -> Optional[Dict[str, Any]]:
    query = """
    INSERT INTO machines (name, code, status)
    VALUES (%s, %s, %s)
    RETURNING *
    """
    result = execute_query(query, (machine.name, machine.code, machine.status))
    return result[0] if result else None

def get_all_machines() -> List[Dict[str, Any]]:
    query = "SELECT * FROM machines ORDER BY created_at DESC"
    return execute_query(query) or []

def update_machine(machine_id: str, machine: MachineUpdate) -> Optional[Dict[str, Any]]:
    # Build dynamic update query
    fields = []
    values = []
    
    if machine.name:
        fields.append("name = %s")
        values.append(machine.name)
    if machine.code:
        fields.append("code = %s")
        values.append(machine.code)
    if machine.status:
        fields.append("status = %s")
        values.append(machine.status)
        
    if not fields:
        return get_machine_by_id(machine_id)
        
    values.append(machine_id)
    query = f"UPDATE machines SET {', '.join(fields)} WHERE id = %s RETURNING *"
    result = execute_query(query, tuple(values))
    return result[0] if result else None

def get_machine_by_id(machine_id: str) -> Optional[Dict[str, Any]]:
    query = "SELECT * FROM machines WHERE id = %s"
    result = execute_query(query, (machine_id,))
    return result[0] if result else None

# ============================================
# BOM OPERATIONS
# ============================================

def create_bom(bom: BOMCreate) -> Optional[Dict[str, Any]]:
    # Check if BOM already exists for this product? 
    # The requirement imply one BOM per finished product (composite of multiple raw materials)
    
    # We will delete existing BOM items for this finished product and recreate
    execute_query("DELETE FROM bill_of_materials WHERE finished_product_id = %s", (str(bom.finished_product_id),))
    
    created_items = []
    for item in bom.items:
        query = """
        INSERT INTO bill_of_materials (finished_product_id, raw_material_id, quantity, unit)
        VALUES (%s, %s, %s, %s)
        RETURNING *
        """
        result = execute_query(query, (
            str(bom.finished_product_id),
            str(item.raw_material_id),
            item.quantity,
            item.unit
        ))
        if result:
            created_items.append(result[0])
            
    return {"finished_product_id": bom.finished_product_id, "items": created_items}

def get_bom_by_product_id(product_id: str) -> List[Dict[str, Any]]:
    query = """
    SELECT bom.*, p.name as raw_material_name
    FROM bill_of_materials bom
    JOIN products p ON p.id = bom.raw_material_id
    WHERE bom.finished_product_id = %s
    """
    return execute_query(query, (product_id,)) or []

# ============================================
# PRODUCTION ENTRY OPERATIONS
# ============================================

def generate_batch_number(date_obj: date) -> str:
    """Format: BATCH-YYYYMMDD-XXX"""
    date_str = date_obj.strftime("%Y%m%d")
    prefix = f"BATCH-{date_str}"
    
    # Get count of batches for this date
    query = "SELECT COUNT(*) as count FROM batches WHERE production_date = %s"
    result = execute_query(query, (date_obj,))
    count = result[0]['count'] if result else 0
    
    sequence = str(count + 1).zfill(3)
    return f"{prefix}-{sequence}"

def create_production_entry(entry: ProductionEntryCreate, user_id: str) -> Optional[Dict[str, Any]]:
    """
    Creates production entry, generates batch, updates stock:
    1. Create Entry
    2. Generate Batch
    3. Add Finished Product Stock
    4. Deduct Raw Material Stock (based on BOM)
    """
    
    # 1. Product Validation
    product = get_product_by_id(str(entry.product_id))
    if not product:
        raise ValueError("Product not found")

    if entry.batch_number:
        # Use provided batch number
        batch_number = entry.batch_number
    else:
        # Generate new batch number
        batch_number = generate_batch_number(entry.date)
    
    # Start Transaction (implicitly handled by execute_query usually, but we need meaningful sequence)
    # Ideally should be a single transaction block. 
    # For now, we will proceed step-by-step. If fail, might need manual rollback or use a proper transaction context if available.
    # Assuming optimistic success for now.
    
    # 2. PROCESSS STOCK UPDATES
    
    # A. Add Finished Goods Stock
    update_product_stock(str(entry.product_id), float(entry.quantity))
    
    # B. Deduct Raw Materials
    bom_items = get_bom_by_product_id(str(entry.product_id))
    for bom_item in bom_items:
        required_qty = float(bom_item['quantity']) * float(entry.quantity)
        # Deduct stock (allow negative validation should be in product crud or ignored here)
        update_product_stock(str(bom_item['raw_material_id']), -required_qty)
    
    # 3. Create Production Entry
    query = """
    INSERT INTO production_entries (
        date, shift, product_id, quantity, unit, batch_number, remarks, created_by
    )
    VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
    RETURNING *
    """
    entry_result = execute_query(query, (
        entry.date,
        entry.shift,
        str(entry.product_id),
        entry.quantity,
        entry.unit,
        batch_number,
        entry.remarks,
        user_id
    ))
    
    if not entry_result:
        raise ValueError("Failed to create production entry")
        
    created_entry = entry_result[0]
    
    # 4. Create Batch Record
    batch_query = """
    INSERT INTO batches (
        batch_number, production_entry_id, product_id, production_date, quantity, status
    )
    VALUES (%s, %s, %s, %s, %s, 'active')
    """
    execute_query(batch_query, (
        batch_number,
        created_entry['id'],
        str(entry.product_id),
        entry.date,
        entry.quantity
    ))
    
    return get_production_entry_by_id(created_entry['id'])

def update_production_entry(entry_id: str, entry: ProductionEntryCreate, user_id: str) -> Optional[Dict[str, Any]]:
    """
    Updates production entry.
    CRITICAL: Handles stock reversal and re-application.
    Constraint: Can only edit on same date (enforced by caller or here? Let's enforce logic).
    """
    current_entry = get_production_entry_by_id(entry_id)
    if not current_entry:
        return None
        
    # 1. REVERT OLD STOCK
    # A. Remove Finished Goods Stock (Old Qty)
    update_product_stock(str(current_entry['product_id']), -float(current_entry['quantity']))
    
    # B. Add Back Raw Materials (Old Qty, Old BOM)
    old_bom_items = get_bom_by_product_id(str(current_entry['product_id']))
    for bom_item in old_bom_items:
        required_qty = float(bom_item['quantity']) * float(current_entry['quantity'])
        update_product_stock(str(bom_item['raw_material_id']), required_qty)
        
    # 2. APPLY NEW STOCK
    # A. Add Finished Goods Stock (New Qty)
    update_product_stock(str(entry.product_id), float(entry.quantity))
    
    # B. Deduct Raw Materials (New Qty, New BOM)
    new_bom_items = get_bom_by_product_id(str(entry.product_id))
    for bom_item in new_bom_items:
        required_qty = float(bom_item['quantity']) * float(entry.quantity)
        update_product_stock(str(bom_item['raw_material_id']), -required_qty)
        
    # 3. UPDATE ENTRY
    query = """
    UPDATE production_entries
    SET date = %s, shift = %s, product_id = %s, quantity = %s, unit = %s, remarks = %s
    WHERE id = %s
    RETURNING *
    """
    result = execute_query(query, (
        entry.date,
        entry.shift,
        str(entry.product_id),
        entry.quantity,
        entry.unit,
        entry.remarks,
        entry_id
    ))
    
    if not result:
        return None
        
    updated_entry = result[0]
    
    # 4. UPDATE BATCH (If exists)
    # Batch usually tracks the production run. If we change product/quantity/date, batch might need update.
    # Assuming batch number stays same for tracing even if edited? 
    # Or should we regenerate batch number if date changes? Plan says "Same day only", so date shouldn't change much.
    # Let's update quantity and product in batch.
    
    execute_query("""
        UPDATE batches 
        SET quantity = %s, product_id = %s, production_date = %s
        WHERE production_entry_id = %s
    """, (entry.quantity, str(entry.product_id), entry.date, entry_id))
    
    return get_production_entry_by_id(updated_entry['id'])

def delete_production_entry(entry_id: str) -> bool:
    """
    Deletes production entry and reverses stock impacts.
    """
    current_entry = get_production_entry_by_id(entry_id)
    if not current_entry:
        return False
        
    # 1. REVERT STOCK
    # A. Remove Finished Goods Stock
    from app.crud.product_crud import update_product_stock
    update_product_stock(str(current_entry['product_id']), -float(current_entry['quantity']))
    
    # B. Add Back Raw Materials
    bom_items = get_bom_by_product_id(str(current_entry['product_id']))
    for bom_item in bom_items:
        required_qty = float(bom_item['quantity']) * float(current_entry['quantity'])
        update_product_stock(str(bom_item['raw_material_id']), required_qty)
        
    # 2. DELETE BATCH
    execute_query("DELETE FROM batches WHERE production_entry_id = %s", (entry_id,))
    
    # 3. DELETE ENTRY
    execute_query("DELETE FROM production_entries WHERE id = %s", (entry_id,))
    return True

def get_production_entries(
    date_from: Optional[date] = None,
    date_to: Optional[date] = None,
    shift: Optional[str] = None,
    product_id: Optional[str] = None,
    unit: Optional[str] = None
) -> List[Dict[str, Any]]:
    
    query = """
    SELECT 
        pe.*,
        p.name as product_name,
        u.name as created_by_name
    FROM production_entries pe
    JOIN products p ON p.id = pe.product_id
    LEFT JOIN users u ON u.id = pe.created_by
    WHERE 1=1
    """
    params = []
    
    if date_from:
        query += " AND pe.date >= %s"
        params.append(date_from)
    
    if date_to:
        query += " AND pe.date <= %s"
        params.append(date_to)
        
    if shift:
        query += " AND pe.shift = %s"
        params.append(shift)
        
    if product_id:
        query += " AND pe.product_id = %s"
        params.append(product_id)

    if unit:
        query += " AND pe.unit = %s"
        params.append(unit)
        
    query += " ORDER BY pe.date DESC, pe.created_at DESC"
    
    return execute_query(query, tuple(params)) or []

def get_production_entry_by_id(entry_id: str) -> Optional[Dict[str, Any]]:
    query = """
    SELECT 
        pe.*,
        p.name as product_name
    FROM production_entries pe
    JOIN products p ON p.id = pe.product_id
    WHERE pe.id = %s
    """
    result = execute_query(query, (entry_id,))
    return result[0] if result else None

# ============================================
# MACHINE PRODUCTION OPERATIONS
# ============================================

def add_machine_production(data: MachineProductionCreate) -> Optional[Dict[str, Any]]:
    query = """
    INSERT INTO machine_production (machine_id, product_id, date, shift, quantity)
    VALUES (%s, %s, %s, %s, %s)
    RETURNING *
    """
    result = execute_query(query, (
        str(data.machine_id),
        str(data.product_id),
        data.date,
        data.shift,
        data.quantity
    ))
    
    # Optionally update Machine total production
    if result:
        execute_query(
            "UPDATE machines SET total_production = total_production + %s WHERE id = %s",
            (data.quantity, str(data.machine_id))
        )
        
    return result[0] if result else None

def update_machine_production(production_id: str, data: MachineProductionUpdate) -> Optional[Dict[str, Any]]:
    # 1. Get current record
    current = execute_query("SELECT * FROM machine_production WHERE id = %s", (production_id,))
    if not current:
        return None
    current = current[0]

    # 2. Build dynamic update
    fields = []
    values = []
    
    if data.machine_id:
        fields.append("machine_id = %s")
        values.append(str(data.machine_id))
    if data.product_id:
        fields.append("product_id = %s")
        values.append(str(data.product_id))
    if data.date:
        fields.append("date = %s")
        values.append(data.date)
    if data.shift:
        fields.append("shift = %s")
        values.append(data.shift)
    
    # Special handling for quantity to update machine totals
    if data.quantity is not None:
        fields.append("quantity = %s")
        values.append(data.quantity)
        
        # Update machine total_production: subtract old, add new
        diff = data.quantity - current['quantity']
        target_machine_id = str(data.machine_id) if data.machine_id else str(current['machine_id'])
        
        # If machine changed, we need to subtract from old and add to new
        if data.machine_id and str(data.machine_id) != str(current['machine_id']):
             # Subtract from old
             execute_query("UPDATE machines SET total_production = total_production - %s WHERE id = %s", (current['quantity'], str(current['machine_id'])))
             # Add to new
             execute_query("UPDATE machines SET total_production = total_production + %s WHERE id = %s", (data.quantity, str(data.machine_id)))
        else:
             # Balance the diff on the same machine
             execute_query("UPDATE machines SET total_production = total_production + %s WHERE id = %s", (diff, target_machine_id))

    if not fields:
        return get_machine_production_by_id(production_id)
    values.append(production_id)
    query = f"UPDATE machine_production SET {', '.join(fields)} WHERE id = %s RETURNING *"
    result = execute_query(query, tuple(values))
    
    return get_machine_production_by_id(production_id)

def delete_machine_production(production_id: str) -> bool:
    """
    Deletes machine production record and updates machine totals.
    """
    current = execute_query("SELECT * FROM machine_production WHERE id = %s", (production_id,))
    if not current:
        return False
    current = current[0]
    
    # Subtract from machine total
    execute_query(
        "UPDATE machines SET total_production = total_production - %s WHERE id = %s",
        (current['quantity'], str(current['machine_id']))
    )
    
    # Delete record
    execute_query("DELETE FROM machine_production WHERE id = %s", (production_id,))
    return True

def get_machine_production_by_id(production_id: str) -> Optional[Dict[str, Any]]:
    query = """
    SELECT mp.*, m.name as machine_name, p.name as product_name
    FROM machine_production mp
    JOIN machines m ON m.id = mp.machine_id
    JOIN products p ON p.id = mp.product_id
    WHERE mp.id = %s
    """
    result = execute_query(query, (production_id,))
    return result[0] if result else None

def get_machine_production(machine_id: Optional[str] = None, date_from: Optional[date] = None) -> List[Dict[str, Any]]:
    query = """
    SELECT mp.*, m.name as machine_name, p.name as product_name
    FROM machine_production mp
    JOIN machines m ON m.id = mp.machine_id
    JOIN products p ON p.id = mp.product_id
    WHERE 1=1
    """
    params = []
    
    if machine_id:
        query += " AND mp.machine_id = %s"
        params.append(machine_id)
        
    if date_from:
        query += " AND mp.date >= %s"
        params.append(date_from)
        
    query += " ORDER BY mp.date DESC"
    return execute_query(query, tuple(params)) or []

# ============================================
# LABOUR OPERATIONS
# ============================================

def add_labour_attendance(data: LabourAttendanceCreate) -> Optional[Dict[str, Any]]:
    query = """
    INSERT INTO labour_attendance (date, labour_name, labour_count, attendance_status, output_quantity)
    VALUES (%s, %s, %s, %s, %s)
    RETURNING *
    """
    result = execute_query(query, (
        data.date,
        data.labour_name,
        data.labour_count,
        data.attendance_status,
        data.output_quantity
    ))
    return result[0] if result else None

def get_labour_attendance(date_from: Optional[date] = None, date_to: Optional[date] = None) -> List[Dict[str, Any]]:
    query = "SELECT * FROM labour_attendance WHERE 1=1"
    params = []
    
    if date_from:
        query += " AND date >= %s"
        params.append(date_from)
        
    if date_to:
        query += " AND date <= %s"
        params.append(date_to)
        
    query += " ORDER BY created_at DESC"
    return execute_query(query, tuple(params)) or []

def get_labour_attendance_by_id(attendance_id: str) -> Optional[Dict[str, Any]]:
    query = "SELECT * FROM labour_attendance WHERE id = %s"
    result = execute_query(query, (attendance_id,))
    return result[0] if result else None

def delete_labour_attendance(attendance_id: str) -> bool:
    query = "DELETE FROM labour_attendance WHERE id = %s RETURNING id"
    result = execute_query(query, (attendance_id,))
    return bool(result)

def update_labour_attendance(attendance_id: str, data: LabourAttendanceUpdate) -> Optional[Dict[str, Any]]:
    fields = []
    values = []
    
    update_data = data.dict(exclude_unset=True)
    if not update_data:
        return get_labour_attendance_by_id(attendance_id)
        
    for key, value in update_data.items():
        fields.append(f"{key} = %s")
        values.append(value)
        
    values.append(attendance_id)
    query = f"UPDATE labour_attendance SET {', '.join(fields)} WHERE id = %s RETURNING *"
    result = execute_query(query, tuple(values))
    return result[0] if result else None

# ============================================
# BATCH OPERATIONS
# ============================================

def get_batches(
    product_id: Optional[str] = None, 
    status: Optional[str] = None,
    date_from: Optional[date] = None,
    date_to: Optional[date] = None,
    search: Optional[str] = None
) -> List[Dict[str, Any]]:
    query = """
    SELECT b.*, p.name as product_name 
    FROM batches b
    JOIN products p ON p.id = b.product_id
    WHERE 1=1
    """
    params = []
    
    if product_id:
        query += " AND b.product_id = %s"
        params.append(product_id)
        
    if status:
        query += " AND b.status = %s"
        params.append(status)

    if date_from:
        query += " AND b.production_date >= %s"
        params.append(date_from)

    if date_to:
        query += " AND b.production_date <= %s"
        params.append(date_to)

    if search:
        query += " AND (b.batch_number ILIKE %s OR p.name ILIKE %s)"
        pattern = f"%{search}%"
        params.extend([pattern, pattern])
        
    query += " ORDER BY b.created_at DESC"
    return execute_query(query, tuple(params)) or []

# ============================================
# REPORT OPERATIONS
# ============================================

def get_production_reports(
    report_type: str,
    date_from: Optional[date] = None,
    date_to: Optional[date] = None,
    product_id: Optional[str] = None,
    machine_id: Optional[str] = None,
    shift: Optional[str] = None
) -> List[Dict[str, Any]]:
    
    params = []
    
    if report_type == 'machine_wise':
        # Machine production comes from machine_production table
        query = """
        SELECT 
            mp.date,
            m.name as machine_name,
            p.name as product_name,
            SUM(mp.quantity) as quantity,
            mp.shift
        FROM machine_production mp
        JOIN machines m ON m.id = mp.machine_id
        JOIN products p ON p.id = mp.product_id
        WHERE 1=1
        """
        if machine_id:
            query += " AND mp.machine_id = %s"
            params.append(machine_id)
            
        if date_from:
            query += " AND mp.date >= %s"
            params.append(date_from)
            
        if date_to:
            query += " AND mp.date <= %s"
            params.append(date_to)
            
        if product_id:
            query += " AND mp.product_id = %s"
            params.append(product_id)
            
        if shift:
            query += " AND mp.shift = %s"
            params.append(shift)
            
        query += " GROUP BY mp.date, m.name, p.name, mp.shift ORDER BY mp.date DESC"
        
    else:
        # Other reports come from production_entries
        select_clause = ""
        group_by_clause = ""
        
        if report_type == 'date_wise':
            select_clause = "pe.date, p.name as product, SUM(pe.quantity) as quantity, pe.shift"
            group_by_clause = "pe.date, p.name, pe.shift"
        elif report_type == 'product_wise':
            select_clause = "p.name as product, SUM(pe.quantity) as quantity"
            group_by_clause = "p.name"
        elif report_type == 'shift_wise':
            select_clause = "pe.shift, SUM(pe.quantity) as quantity, p.name as product"
            group_by_clause = "pe.shift, p.name"
        else:
            # Default to basic listing if type unknown, or handle error
            return []

        query = f"""
        SELECT {select_clause}
        FROM production_entries pe
        JOIN products p ON p.id = pe.product_id
        WHERE 1=1
        """
        
        if date_from:
            query += " AND pe.date >= %s"
            params.append(date_from)
            
        if date_to:
            query += " AND pe.date <= %s"
            params.append(date_to)
            
        if product_id:
            query += " AND pe.product_id = %s"
            params.append(product_id)
            
        if shift:
            query += " AND pe.shift = %s"
            params.append(shift)
            
        query += f" GROUP BY {group_by_clause} ORDER BY quantity DESC"

    return execute_query(query, tuple(params)) or []
