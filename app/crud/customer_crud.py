from app.core.database import execute_query
from app.schemas.sales_schema import CustomerCreate, CustomerUpdate
from typing import Optional, Dict, Any, List
from datetime import datetime

def generate_customer_id() -> str:
    """Generate sequential customer ID (e.g., CUST001)"""
    query = "SELECT MAX(customer_id) as max_id FROM customers WHERE customer_id LIKE 'CUST%'"
    result = execute_query(query)
    
    if not result or not result[0]['max_id']:
        return "CUST001"
    
    try:
        current_max = result[0]['max_id']
        # Extract number part
        num_part = int(current_max.replace("CUST", ""))
        return f"CUST{num_part + 1:03d}"
    except:
        return f"CUST{datetime.now().strftime('%Y%m%d%H%M')}"

def create_customer(customer: CustomerCreate) -> Optional[Dict[str, Any]]:
    """Create a new customer (Shopkeeper) or Dealer"""
    
    if customer.lead_type == 'dealer':
        from app.crud.dealer_crud import create_dealer
        result = create_dealer(customer)
        if result and 'dealer' in result:
            # Normalize to match CustomerResponse schema
            dealer = result['dealer']
            return {
                "id": dealer['id'],
                "name": dealer['business_name'],
                "area": dealer['area'],
                "route": "N/A",
                "contact_person": dealer['owner_name'],
                "mobile": dealer['mobile'],
                "email": dealer['email'],
                "address": dealer['address'],
                "credit_limit": dealer['credit_limit'],
                "outstanding_amount": 0,
                "credit_status": "ok",
                "is_active": dealer['is_active'],
                "customer_type": "dealer",
                "created_at": datetime.now()
            }
        return None


    # Default logic for shopkeeper
    # Generate ID
    customer_id = generate_customer_id()
    
    query = """
    INSERT INTO customers (
        customer_id, name, area, route, contact_person, mobile, email, 
        address, credit_limit, is_active
    )
    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, TRUE)
    RETURNING *, 'shopkeeper' as customer_type
    """
    
    result = execute_query(query, (
        customer_id,
        customer.name,
        customer.area,
        customer.route,
        customer.contact_person,
        customer.mobile,
        customer.email,
        customer.address,
        float(customer.credit_limit) if customer.credit_limit else 0
    ))
    
    return result[0] if result else None


def get_customer_by_id(customer_id: str) -> Optional[Dict[str, Any]]:
    """Get customer by ID (non-deleted)"""
    query = "SELECT * FROM customers WHERE id = %s AND deleted_at IS NULL"
    result = execute_query(query, (customer_id,))
    return result[0] if result else None

def get_all_customers(
    search: Optional[str] = None,
    area: Optional[str] = None,
    route: Optional[str] = None
) -> List[Dict[str, Any]]:
    """Get all customers (Shopkeepers) AND Dealers with optional filters"""
    
    # Base params for customers
    c_params = []
    c_where = ["c.is_active = TRUE AND c.deleted_at IS NULL"]
    if search:
        c_where.append("(c.name ILIKE %s OR c.contact_person ILIKE %s OR c.mobile ILIKE %s)")
        search_pattern = f"%{search}%"
        c_params.extend([search_pattern, search_pattern, search_pattern])
    if area:
        c_where.append("c.area = %s")
        c_params.append(area)
    if route:
        c_where.append("c.route = %s")
        c_params.append(route)
    
    # Base params for dealers
    d_params = []
    d_where = ["d.is_active = TRUE AND d.deleted_at IS NULL"]
    if search:
        d_where.append("(d.business_name ILIKE %s OR d.mobile ILIKE %s)")
        search_pattern = f"%{search}%"
        d_params.extend([search_pattern, search_pattern])
    
    # Composite UNION query with explicit aliases
    query = f"""
    (
        SELECT 
            c.id, c.name, c.area, c.route, c.contact_person, c.mobile, c.email, c.address, 
            c.credit_limit, c.outstanding_amount, c.credit_status, c.is_active, 
            'shopkeeper' as customer_type, c.created_at
        FROM customers c
        WHERE {" AND ".join(c_where)}
    )
    UNION ALL
    (
        SELECT 
            d.id, d.business_name as name, d.area, 'N/A' as route, d.owner_name as contact_person, d.mobile, d.email, d.address,
            COALESCE(d.credit_limit, 0) as credit_limit, 0 as outstanding_amount, 'ok' as credit_status, d.is_active,
            'dealer' as customer_type, d.created_at
        FROM dealers d
        WHERE {" AND ".join(d_where)}
    )
    ORDER BY created_at DESC
    """
    
    total_params = c_params + d_params
    
    result = execute_query(query, tuple(total_params))
    return result if result else []



def update_customer(customer_id: str, customer: CustomerUpdate) -> Optional[Dict[str, Any]]:
    """Update customer"""
    update_fields = []
    params = []
    
    if customer.name is not None:
        update_fields.append("name = %s")
        params.append(customer.name)
    if customer.area is not None:
        update_fields.append("area = %s")
        params.append(customer.area)
    if customer.route is not None:
        update_fields.append("route = %s")
        params.append(customer.route)
    if customer.contact_person is not None:
        update_fields.append("contact_person = %s")
        params.append(customer.contact_person)
    if customer.mobile is not None:
        update_fields.append("mobile = %s")
        params.append(customer.mobile)
    if customer.email is not None:
        update_fields.append("email = %s")
        params.append(customer.email)
    if customer.address is not None:
        update_fields.append("address = %s")
        params.append(customer.address)
    if customer.credit_limit is not None:
        update_fields.append("credit_limit = %s")
        params.append(customer.credit_limit)
    if customer.outstanding_amount is not None:
        update_fields.append("outstanding_amount = %s")
        params.append(customer.outstanding_amount)
    if customer.credit_status is not None:
        update_fields.append("credit_status = %s")
        params.append(customer.credit_status)
    if customer.is_active is not None:
        update_fields.append("is_active = %s")
        params.append(customer.is_active)
    
    if not update_fields:
        return None
    
    params.append(customer_id)
    query = f"UPDATE customers SET {', '.join(update_fields)} WHERE id = %s RETURNING *"
    
    result = execute_query(query, tuple(params))
    return result[0] if result else None

def update_customer_outstanding(customer_id: str, amount: float) -> bool:
    """Update customer outstanding amount and credit status"""
    query = """
    UPDATE customers 
    SET outstanding_amount = %s,
        credit_status = CASE 
            WHEN %s > credit_limit THEN 'over_limit'
            ELSE 'ok'
        END
    WHERE id = %s
    """
    execute_query(query, (amount, amount, customer_id))
    return True

def delete_customer(customer_id: str, user_id: str) -> bool:
    """
    Soft delete customer (shopkeeper) or dealer
    
    NOTE: Customers (shopkeepers) are stored ONLY in the 'customers' table.
          Dealers are stored ONLY in the 'dealers' table.
          These are separate entities in separate tables.
    """
    # Check if it's a customer (shopkeeper) in the customers table ONLY
    customer_check = execute_query(
        "SELECT id FROM customers WHERE id = %s AND deleted_at IS NULL",
        (customer_id,)
    )
    
    if customer_check:
        # It's a customer (shopkeeper) - soft delete from customers table
        query = """
        UPDATE customers 
        SET deleted_at = NOW(), 
            deleted_by = %s,
            is_active = FALSE
        WHERE id = %s AND deleted_at IS NULL
        """
        execute_query(query, (user_id, customer_id))
        return True
    
    # Check if it's a dealer in the dealers table ONLY
    dealer_check = execute_query(
        "SELECT id FROM dealers WHERE id = %s AND deleted_at IS NULL",
        (customer_id,)
    )
    
    if dealer_check:
        # It's a dealer - soft delete from dealers table
        execute_query(
            """
            UPDATE dealers 
            SET deleted_at = NOW(), 
                deleted_by = %s,
                is_active = FALSE
            WHERE id = %s AND deleted_at IS NULL
            """,
            (user_id, customer_id)
        )
        return True
    
    # Not found in either customers or dealers table
    return False
