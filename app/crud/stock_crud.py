from app.core.database import execute_query
from app.schemas.stock_schema import LocationCreate, TransactionCreate, TransferCreate
from app.crud.product_crud import update_product_stock, get_product_by_id
from typing import List, Dict, Any, Optional
from datetime import date
import uuid

# ============================================
# LOCATION OPERATIONS
# ============================================

def create_location(location: LocationCreate) -> Optional[Dict[str, Any]]:
    query = """
    INSERT INTO locations (name, type, address, contact_person, contact_number)
    VALUES (%s, %s, %s, %s, %s)
    RETURNING *
    """
    result = execute_query(query, (
        location.name,
        location.type,
        location.address,
        location.contact_person,
        location.contact_number
    ))
    return result[0] if result else None

def get_all_locations() -> List[Dict[str, Any]]:
    query = "SELECT * FROM locations WHERE is_active = TRUE ORDER BY name"
    return execute_query(query) or []

def get_location_by_id(location_id: str) -> Optional[Dict[str, Any]]:
    query = "SELECT * FROM locations WHERE id = %s"
    result = execute_query(query, (location_id,))
    return result[0] if result else None

# ============================================
# STOCK SUUMMARY OPERATIONS
# ============================================

def get_stock_summary() -> List[Dict[str, Any]]:
    """
    Fetches global stock summary from products table.
    """
    query = """
    SELECT 
        id as product_id,
        name as product_name,
        stock_quantity as quantity,
        price,
        min_stock_level
    FROM products
    WHERE is_active = TRUE AND deleted_at IS NULL
    ORDER BY created_at DESC
    """
    return execute_query(query) or []

def get_location_inventory(location_id: str) -> List[Dict[str, Any]]:
    """
    Fetch inventory for a specific location.
    """
    query = """
    SELECT 
        p.id as product_id,
        p.name as product_name,
        psl.quantity,
        p.unit,
        p.price,
        (psl.quantity * p.price) as value
    FROM product_stock_locations psl
    JOIN products p ON p.id = psl.product_id
    WHERE psl.location_id = %s AND psl.quantity > 0
    ORDER BY psl.created_at DESC
    """
    return execute_query(query, (location_id,)) or []

def get_low_stock_alerts() -> List[Dict[str, Any]]:
    """
    Fetches products where stock_quantity <= min_stock_level
    """
    query = """
    SELECT 
        id as product_id,
        name as product_name,
        stock_quantity as quantity,
        min_stock_level
    FROM products
    WHERE 
        stock_quantity <= min_stock_level 
        AND is_active = TRUE 
        AND deleted_at IS NULL
    ORDER BY stock_quantity ASC
    """
    return execute_query(query) or []

# ============================================
# STOCK TRANSACTION OPERATIONS
# ============================================

def update_location_stock(product_id: str, location_id: str, quantity_change: float):
    """
    Updates stock for a specific product at a specific location.
    If record doesn't exist, create it.
    """
    # Check if record exists
    check_query = "SELECT * FROM product_stock_locations WHERE product_id = %s AND location_id = %s"
    existing = execute_query(check_query, (product_id, location_id))
    
    if existing:
        update_query = """
        UPDATE product_stock_locations 
        SET quantity = quantity + %s
        WHERE product_id = %s AND location_id = %s
        RETURNING quantity
        """
        execute_query(update_query, (quantity_change, product_id, location_id))
    else:
        # Create new record (ensure quantity isn't negative if starting fresh, though logic should prevent this)
        insert_query = """
        INSERT INTO product_stock_locations (product_id, location_id, quantity)
        VALUES (%s, %s, %s)
        """
        # If quantity_change is negative here, it means we are trying to deduct from non-existent stock location record.
        # We'll allow it for now (creation) and let database constraint or logic handle it?
        # Ideally, we start with 0 + change.
        initial_qty = max(0, quantity_change) 
        execute_query(insert_query, (product_id, location_id, initial_qty))

def create_transaction(txn: TransactionCreate, user_id: str) -> Optional[Dict[str, Any]]:
    """
    Handles Inward/Outward transactions.
    Updates:
    1. stock_transactions table
    2. product_stock_locations table
    3. products table (Global Stock)
    """
    
    # 1. Determine direction for math
    qty_change = txn.quantity if txn.type == 'inward' else -txn.quantity
    
    # 2. Create Transaction Record
    query = """
    INSERT INTO stock_transactions (
        date, type, product_id, source_location_id, destination_location_id, 
        quantity, reason, reference_id, created_by
    )
    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
    RETURNING id
    """
    
    # For inward: source is None (external), dest is current location
    # For outward: source is current location, dest is None (external/customer)
    # BUT schema has source/dest. 
    # Let's map: 
    # Inward: dest = txn.source_location_id (the location receiving stock), source = NULL
    # Outward: source = txn.source_location_id (the location sending stock), dest = NULL
    
    src_loc = txn.source_location_id if txn.type == 'outward' else None
    dest_loc = txn.source_location_id if txn.type == 'inward' else None
    
    txn_id = execute_query(query, (
        txn.date,
        txn.type,
        str(txn.product_id),
        str(src_loc) if src_loc else None,
        str(dest_loc) if dest_loc else None,
        txn.quantity,
        txn.reason,
        txn.reference_id,
        user_id
    ))
    
    if not txn_id:
        return None
        
    # 3. Update Location Stock
    target_loc = txn.source_location_id # whether inward or outward, this is the affected location
    update_location_stock(str(txn.product_id), str(target_loc), qty_change)
    
    # 4. Update Global Stock
    update_product_stock(str(txn.product_id), qty_change)
    
    return {"id": txn_id[0]['id'], "message": "Transaction recorded successfully"}

def create_transfer(txn: TransferCreate, user_id: str) -> Optional[Dict[str, Any]]:
    """
    Handles Stock Transfer between locations.
    Updates:
    1. stock_transactions table
    2. product_stock_locations (Source - qty)
    3. product_stock_locations (Dest + qty)
    4. NO CHANGE to Global Stock
    """
    
    # 1. Create Transaction Record
    query = """
    INSERT INTO stock_transactions (
        date, type, product_id, source_location_id, destination_location_id, 
        quantity, reason, created_by
    )
    VALUES (%s, 'transfer', %s, %s, %s, %s, %s, %s)
    RETURNING id
    """
    
    txn_id = execute_query(query, (
        txn.date,
        str(txn.product_id),
        str(txn.source_location_id),
        str(txn.destination_location_id),
        txn.quantity,
        txn.reason,
        user_id
    ))
    
    if not txn_id:
        return None
        
    # 2. Deduct from Source
    update_location_stock(str(txn.product_id), str(txn.source_location_id), -txn.quantity)
    
    # 3. Add to Destination
    update_location_stock(str(txn.product_id), str(txn.destination_location_id), txn.quantity)
    
    return {"id": txn_id[0]['id'], "message": "Stock transferred successfully"}

# ============================================
# LEDGER OPERATIONS
# ============================================

def get_stock_ledger(
    date_from: Optional[date] = None,
    date_to: Optional[date] = None,
    product_id: Optional[str] = None
) -> List[Dict[str, Any]]:
    
    query = """
    SELECT 
        t.id,
        t.date,
        t.type,
        p.name as product_name,
        COALESCE(sl.name, 'External') as source_name,
        COALESCE(dl.name, 'External') as dest_name,
        t.quantity,
        t.reason
    FROM stock_transactions t
    JOIN products p ON p.id = t.product_id
    LEFT JOIN locations sl ON sl.id = t.source_location_id
    LEFT JOIN locations dl ON dl.id = t.destination_location_id
    WHERE 1=1
    """
    params = []
    
    if date_from:
        query += " AND t.date >= %s"
        params.append(date_from)
        
    if date_to:
        query += " AND t.date <= %s"
        params.append(date_to)
        
    if product_id:
        query += " AND t.product_id = %s"
        params.append(product_id)
        
    query += " ORDER BY t.date DESC, t.created_at DESC"
    
    results = execute_query(query, tuple(params))
    
    # Process results to match expected frontend format
    formatted_results = []
    if results:
        for row in results:
            location_name = "Unknown"
            in_qty = None
            out_qty = None
            
            if row['type'] == 'inward':
                location_name = row['dest_name']
                in_qty = row['quantity']
            elif row['type'] == 'outward':
                location_name = row['source_name']
                out_qty = row['quantity']
            elif row['type'] == 'transfer':
                location_name = f"{row['source_name']} -> {row['dest_name']}"
                # logic for transfer ledger display depends on perspective.
                # Global ledger: shows movement.
                out_qty = row['quantity'] # Treat as movement qty
                
            formatted_results.append({
                "id": str(row['id']),
                "date": row['date'],
                "type": row['type'],
                "productName": row['product_name'],
                "locationName": location_name,
                "inQuantity": in_qty,
                "outQuantity": out_qty,
                "reason": row['reason']
                # Balance calculation is complex for filtered range, omitting for now
            })
            
    return formatted_results
