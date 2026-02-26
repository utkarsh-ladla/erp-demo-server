from app.core.database import execute_query
from app.schemas.sales_schema import OrderCreate
from typing import List, Dict, Any, Optional

def generate_order_id() -> str:
    query = "SELECT COUNT(*) as count FROM sales"
    result = execute_query(query)
    count = result[0]['count'] if result else 0
    return f"ORD-{str(count + 1).zfill(3)}"

def create_order(order: OrderCreate) -> Optional[Dict[str, Any]]:
    order_id = generate_order_id()
    gst_rate = 0.18
    gst = order.amount * gst_rate
    total = order.amount + gst
    
    final_customer_name = order.customer_name
    customer_uuid = order.customer_id
    
    # If customer_id is provided, fetch the name from customers table
    if customer_uuid:
        cust_query = "SELECT name FROM customers WHERE id = %s"
        cust_result = execute_query(cust_query, (str(customer_uuid),))
        if cust_result:
            final_customer_name = cust_result[0]['name']
    
    if not final_customer_name:
         # Fallback or error if no name provided and ID is invalid/missing name
         return None

    query = """
    INSERT INTO sales (order_id, customer_uuid, customer_name, amount, gst, total, status, payment_status)
    VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
    RETURNING *;
    """
    result = execute_query(query, (
        order_id,
        str(customer_uuid) if customer_uuid else None, 
        final_customer_name, 
        order.amount, 
        gst, 
        total, 
        order.status, 
        order.payment_status
    ))
    return result[0] if result else None

def get_all_orders() -> List[Dict[str, Any]]:
    query = "SELECT * FROM sales ORDER BY created_at DESC"
    return execute_query(query) or []

def get_order_by_id(order_id: str) -> Optional[Dict[str, Any]]:
    # Can search by UUID or order_id
    query = "SELECT * FROM sales WHERE id::text = %s OR order_id = %s"
    result = execute_query(query, (order_id, order_id))
    return result[0] if result else None

def delete_order(order_id: str) -> bool:
    query = "DELETE FROM sales WHERE id::text = %s OR order_id = %s RETURNING id"
    result = execute_query(query, (order_id, order_id))
    return True if result else False
