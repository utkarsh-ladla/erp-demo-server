from app.core.database import execute_query
from app.schemas.sales_schema import ProductCreate, ProductUpdate
from typing import Optional, Dict, Any, List

def generate_product_code() -> str:
    """Generate sequential product code (e.g., P001)"""
    query = "SELECT MAX(code) as max_code FROM products WHERE code LIKE 'P%'"
    result = execute_query(query)
    
    if not result or not result[0]['max_code']:
        return "P001"
    
    try:
        current_max = result[0]['max_code']
        # Extract number part
        import re
        match = re.search(r'P(\d+)', current_max)
        if match:
            num = int(match.group(1))
            return f"P{num + 1:03d}"
        return f"P{len(execute_query('SELECT id FROM products')) + 1:03d}"
    except:
        return f"P{len(execute_query('SELECT id FROM products')) + 1:03d}"

def create_product(product: ProductCreate) -> Dict[str, Any]:
    """
    Create a new product. 
    Returns the created product and a flag indicating if it was a re-creation after soft-delete.
    """
    # Auto-generate code if not provided
    if not product.code:
        product.code = generate_product_code()

    # Check if code already exists (active or deleted)
    existing_query = "SELECT * FROM products WHERE code = %s"
    existing = execute_query(existing_query, (product.code,))
    if existing:
        # If it was auto-generated and exists, try again or raise
        if "P" in product.code: # it might have been auto-generated
             # simple retry with a bit more offset if needed, but let's just raise for now
             # as generate_product_code should ideally be robust
             pass
        raise ValueError(f"Product with code '{product.code}' already exists")

    # Check if a soft-deleted product existed with same code/name (legacy check, usually covered by code check)
    soft_deleted_query = "SELECT EXISTS(SELECT 1 FROM products WHERE (code = %s OR name = %s) AND is_deleted = TRUE)"
    was_soft_deleted = execute_query(soft_deleted_query, (product.code, product.name))[0]['exists']

    query = """
    INSERT INTO products (
        name, code, category, unit, unit_type, weight_value, weight_unit, price, 
        factory_name, stock_quantity, min_stock_level
    )
    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
    RETURNING *
    """
    
    result = execute_query(query, (
        product.name,
        product.code,
        product.category,
        product.unit,
        product.unit_type,
        float(product.weight_value) if product.weight_value else 0,
        product.weight_unit,
        product.price,
        product.factory_name,
        product.stock_quantity,
        product.min_stock_level
    ))
    
    product_dict = result[0]
    return product_dict

def get_product_by_id(product_id: str) -> Optional[Dict[str, Any]]:
    """Get product by ID with stock status (non-deleted only)"""
    query = """
    SELECT *,
        CASE 
            WHEN stock_quantity = 0 THEN 'out_of_stock'
            WHEN stock_quantity <= min_stock_level THEN 'low_stock'
            ELSE 'in_stock'
        END as stock_status
    FROM products 
    WHERE id = %s AND is_deleted = FALSE AND deleted_at IS NULL
    """
    result = execute_query(query, (product_id,))
    return result[0] if result else None

def get_product_by_code(product_code: str) -> Optional[Dict[str, Any]]:
    """Get active product by Code"""
    query = "SELECT * FROM products WHERE code = %s AND is_deleted = FALSE AND deleted_at IS NULL"
    result = execute_query(query, (product_code,))
    return result[0] if result else None

def get_all_products(
    search: Optional[str] = None,
    category: Optional[str] = None,
    in_stock: Optional[bool] = None,
    page: int = 1,
    limit: int = 100
) -> List[Dict[str, Any]]:
    """Get all products with optional filters (non-deleted only)"""
    offset = (page - 1) * limit
    
    query = """
    SELECT *,
        CASE 
            WHEN stock_quantity = 0 THEN 'out_of_stock'
            WHEN stock_quantity <= min_stock_level THEN 'low_stock'
            ELSE 'in_stock'
        END as stock_status
    FROM products 
    WHERE is_active = TRUE AND is_deleted = FALSE AND deleted_at IS NULL
    """
    params = []
    
    if search:
        query += " AND (name ILIKE %s OR code ILIKE %s)"
        search_pattern = f"%{search}%"
        params.extend([search_pattern, search_pattern])
    
    if category:
        query += " AND category = %s"
        params.append(category)
    
    if in_stock is not None:
        if in_stock:
            query += " AND stock_quantity > 0"
        else:
            query += " AND stock_quantity = 0"
    
    query += " ORDER BY created_at DESC LIMIT %s OFFSET %s"
    params.extend([limit, offset])
    
    result = execute_query(query, tuple(params))
    return result if result else []

def update_product(product_id: str, product: ProductUpdate) -> Optional[Dict[str, Any]]:
    """Update product"""
    # Check if soft deleted
    check_query = "SELECT is_deleted FROM products WHERE id = %s"
    check_res = execute_query(check_query, (product_id,))
    if not check_res:
        return None
    if check_res[0]['is_deleted']:
        raise ValueError("Cannot update a soft-deleted product")

    update_fields = []
    params = []
    
    if product.name is not None:
        update_fields.append("name = %s")
        params.append(product.name)
    if product.code is not None:
        # Check if code already exists for another active product
        existing = get_product_by_code(product.code)
        if existing and str(existing['id']) != str(product_id):
            raise ValueError(f"Product with code '{product.code}' already exists")
        update_fields.append("code = %s")
        params.append(product.code)
    if product.category is not None:
        update_fields.append("category = %s")
        params.append(product.category)
    if product.unit is not None:
        update_fields.append("unit = %s")
        params.append(product.unit)
    if product.unit_type is not None:
        update_fields.append("unit_type = %s")
        params.append(product.unit_type)
    if product.weight_value is not None:
        update_fields.append("weight_value = %s")
        params.append(product.weight_value)
    if product.weight_unit is not None:
        update_fields.append("weight_unit = %s")
        params.append(product.weight_unit)
    if product.price is not None:
        update_fields.append("price = %s")
        params.append(product.price)
    if product.factory_name is not None:
        update_fields.append("factory_name = %s")
        params.append(product.factory_name)
    if product.stock_quantity is not None:
        update_fields.append("stock_quantity = %s")
        params.append(product.stock_quantity)
    if product.min_stock_level is not None:
        update_fields.append("min_stock_level = %s")
        params.append(product.min_stock_level)
    if product.is_active is not None:
        update_fields.append("is_active = %s")
        params.append(product.is_active)
    
    if not update_fields:
        return get_product_by_id(product_id)
    
    params.append(product_id)
    query = f"UPDATE products SET {', '.join(update_fields)} WHERE id = %s RETURNING *"
    
    result = execute_query(query, tuple(params))
    return result[0] if result else None

def update_product_stock(product_id: str, quantity_change: float) -> bool:
    """Update product stock quantity (add or subtract)"""
    query = """
    UPDATE products 
    SET stock_quantity = stock_quantity + %s
    WHERE id = %s
    """
    execute_query(query, (quantity_change, product_id))
    return True

def check_stock_availability(product_id: str, required_quantity: float) -> Dict[str, Any]:
    """Check if product has sufficient stock"""
    product = get_product_by_id(product_id)
    
    if not product:
        return {"available": False, "message": "Product not found"}
    
    available = product['stock_quantity'] >= required_quantity
    
    return {
        "available": available,
        "current_stock": float(product['stock_quantity']),
        "required": float(required_quantity),
        "message": "Stock available" if available else f"Insufficient stock. Available: {product['stock_quantity']}"
    }

def delete_product(product_id: str, user_id: str) -> Dict[str, Any]:
    """
    Delete product:
    - Permanently if no related entries exist.
    - Soft delete if relations exist.
    """
    # Tables to check for relations
    tables = [
        ("stock_transactions", "product_id"),
        ("order_items", "product_id"),
        ("dealer_orders", "product_id"),
        ("production_entries", "product_id"),
        ("machine_production", "product_id"),
        ("batches", "product_id"),
        ("bill_of_materials", "finished_product_id"),
        ("bill_of_materials", "raw_material_id")
    ]

    has_relations = False
    for table, col in tables:
        # Check if table exists first
        table_exists_query = "SELECT EXISTS(SELECT 1 FROM information_schema.tables WHERE table_name = %s)"
        table_exists = execute_query(table_exists_query, (table,))[0]['exists']
        if not table_exists:
            continue

        check_query = f"SELECT EXISTS(SELECT 1 FROM {table} WHERE {col} = %s)"
        res = execute_query(check_query, (product_id,))
        if res and res[0]['exists']:
            has_relations = True
            break
    
    if has_relations:
        # Soft delete
        query = """
        UPDATE products 
        SET is_deleted = TRUE, 
            deleted_at = NOW(), 
            is_active = FALSE
        WHERE id = %s
        """
        execute_query(query, (product_id,))
        return {"message": "Product deleted successfully"}
    else:
        # Hard delete
        # Must first delete from product_stock_locations if it exists (no audit value if no transactions)
        execute_query("DELETE FROM product_stock_locations WHERE product_id = %s", (product_id,))
        execute_query("DELETE FROM products WHERE id = %s", (product_id,))
        return {"message": "Product deleted successfully"}
