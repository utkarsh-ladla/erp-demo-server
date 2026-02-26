from app.core.database import execute_query
from app.schemas.sales_schema import OrderCreate, OrderStatusUpdate, OrderUpdate
from app.crud.product_crud import get_product_by_id
from app.crud.customer_crud import get_customer_by_id
from typing import Optional, Dict, Any, List
from datetime import datetime
from decimal import Decimal
import logging

logger = logging.getLogger(__name__)

def generate_order_number() -> str:
    """Generate unique order number"""
    query = "SELECT nextval('order_number_seq')"
    result = execute_query(query)
    seq_num = result[0]['nextval'] if result else 1
    
    # Format: ORD-YYYY-NNNN
    year = datetime.now().year
    return f"ORD-{year}-{seq_num:04d}"

def validate_customer_or_dealer(customer_id: str) -> bool:
    """Check if customer_id exists in customers table or dealers table"""
    try:
        # Check customers table
        customer_query = "SELECT id FROM customers WHERE id = %s AND deleted_at IS NULL"
        customer_result = execute_query(customer_query, (customer_id,))
        if customer_result:
            return True
        
        # Check dealers table (must be active and not soft-deleted)
        dealer_query = """
        SELECT id 
        FROM dealers 
        WHERE id = %s 
        AND is_active = TRUE 
        AND deleted_at IS NULL
        """
        dealer_result = execute_query(dealer_query, (customer_id,))
        return bool(dealer_result)
    except Exception as e:
        logger.error(f"Error validating customer {customer_id}: {str(e)}")
        return False

# Statuses that impact product inventory
STOCK_IMPACTING_STATUSES = {'submitted', 'approved', 'dispatched', 'delivered'}

def create_order(order: OrderCreate, salesman_id: str) -> Optional[Dict[str, Any]]:
    """
    Create new order with auto-calculated total
    - Fetches product prices
    - Calculates line totals
    - Calculates order total
    - Creates order and items in transaction
    - Deducts stock ONLY if status is in STOCK_IMPACTING_STATUSES
    """
    # Validate customer or dealer exists
    if not validate_customer_or_dealer(str(order.customer_id)):
        raise ValueError("Customer not found")
    
    # Validate supplier_dealer_id if provided (dealers are ONLY in dealers table)
    if order.supplier_dealer_id:
        supplier_check = execute_query(
            """
            SELECT id 
            FROM dealers 
            WHERE id = %s 
            AND is_active = TRUE
            AND deleted_at IS NULL
            """,
            (str(order.supplier_dealer_id),)
        )
        if not supplier_check:
            raise ValueError(f"Supplier dealer not found or inactive: {order.supplier_dealer_id}")
        
    order_status = (order.status or 'draft').lower()
    is_stock_impacting = order_status in STOCK_IMPACTING_STATUSES

    # Check stock availability if status impacts stock
    if is_stock_impacting:
        from app.crud.product_crud import check_stock_availability
        for item in order.items:
            product_id = str(item.product_id)
            stock_check = check_stock_availability(product_id, float(item.quantity))
            if not stock_check['available']:
                raise ValueError(f"Insufficient stock for product {product_id}. Available: {stock_check['current_stock']}")

    # Calculate totals and prepare items
    total_amount = Decimal('0')
    order_items_data = []
    
    for item in order.items:
        # Get product details
        product = get_product_by_id(str(item.product_id))
        if not product:
            raise ValueError(f"Product {item.product_id} not found")
        
        if not product['is_active']:
            raise ValueError(f"Product {product['name']} is not active")
        
        # Calculate line total
        rate = Decimal(str(product['price']))
        quantity = Decimal(str(item.quantity))
        line_total = rate * quantity
        
        total_amount += line_total
        
        order_items_data.append({
            'product_id': str(item.product_id),
            'product_name': product['name'],
            'quantity': quantity,
            'rate': rate,
            'line_total': line_total
        })
    
    # Generate order number
    order_number = generate_order_number()
    
    # --- Scheme Application Logic (for Dealers) ---
    applied_scheme_id = None
    free_quantity_given = 0
    discount_amount_applied = 0
    
    # Check if customer is a dealer
    dealer_query = "SELECT dealer_code FROM dealers WHERE id = %s AND is_active = TRUE AND deleted_at IS NULL"
    dealer_result = execute_query(dealer_query, (str(order.customer_id),))
    
    if dealer_result:
        # It's a dealer, let's look for active schemes
        # To keep it consistent with dealer_orders, we look for schemes matching any of the products 
        # or global schemes.
        
        # We take the first product as primary for product-specific schemes in this multi-item order
        primary_product_id = str(order.items[0].product_id) if order.items else None
        
        scheme_query = """
        SELECT * FROM dealer_schemes 
        WHERE is_active = TRUE 
        AND (product_id = %s OR product_id IS NULL)
        AND CURRENT_DATE BETWEEN valid_from AND valid_to
        ORDER BY created_at DESC
        """
        schemes = execute_query(scheme_query, (primary_product_id,))
        
        if schemes:
            for scheme in schemes:
                if scheme['scheme_type'] == 'Quantity' and primary_product_id == str(scheme['product_id']):
                    primary_qty = Decimal(str(order.items[0].quantity))
                    if primary_qty >= Decimal(str(scheme['min_quantity'] or 0)):
                        free_quantity_given = float(scheme['free_quantity'] or 0)
                        applied_scheme_id = scheme['id']
                        break
                elif scheme['scheme_type'] == 'Discount':
                    if total_amount >= Decimal(str(scheme['min_order_value'] or 0)):
                        discount_amount_applied = float(total_amount) * (float(scheme['discount_percentage'] or 0) / 100.0)
                        total_amount -= Decimal(str(discount_amount_applied))
                        applied_scheme_id = scheme['id']
                        break

    # Create order
    order_query = """
    INSERT INTO orders (
        order_number, customer_id, salesman_id, order_type,
        delivery_date, delivery_location, payment_mode, payment_status,
        total_amount, remarks, order_status,
        applied_scheme_id, free_quantity_given, discount_amount_applied,
        supplier_dealer_id
    )
    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
    RETURNING id
    """
    
    order_result = execute_query(order_query, (
        order_number,
        str(order.customer_id),
        salesman_id,
        order.order_type,
        order.delivery_date,
        order.delivery_location,
        order.payment_mode,
        order.payment_status,
        total_amount,
        order.remarks,
        order_status,
        applied_scheme_id,
        free_quantity_given,
        discount_amount_applied,
        str(order.supplier_dealer_id) if order.supplier_dealer_id else None
    ))
    
    if not order_result:
        raise ValueError("Failed to create order")
    
    order_id = order_result[0]['id']
    
    # Create order items and update stock if necessary
    for item_data in order_items_data:
        # Insert item
        item_query = """
        INSERT INTO order_items (
            order_id, product_id, product_name, quantity, rate, line_total
        )
        VALUES (%s, %s, %s, %s, %s, %s)
        """
        execute_query(item_query, (
            order_id,
            item_data['product_id'],
            item_data['product_name'],
            item_data['quantity'],
            item_data['rate'],
            item_data['line_total']
        ))
        
        # Deduct stock ONLY if status is in STOCK_IMPACTING_STATUSES
        if is_stock_impacting:
            from app.crud.product_crud import update_product_stock
            update_product_stock(item_data['product_id'], -float(item_data['quantity']))
    
    # Return complete order
    return get_order_by_id(str(order_id))

def get_order_by_id(order_id: str) -> Optional[Dict[str, Any]]:
    """Get order with customer/dealer, salesman, and items"""
    # Get order with customer or dealer details using LEFT JOINs
    order_query = """
    SELECT 
        o.*,
        COALESCE(c.id, dlr.id, o.customer_id) as cust_id,
        COALESCE(c.name, dlr.business_name, 'Unknown Customer/Dealer') as cust_name,
        COALESCE(c.area, dlr.area) as cust_area,
        c.route as cust_route,
        COALESCE(c.contact_person, dlr.owner_name, 'N/A') as cust_contact_person,
        COALESCE(c.mobile, dlr.mobile, 'N/A') as cust_mobile,
        COALESCE(c.email, dlr.email, 'N/A') as cust_email,
        COALESCE(c.address, dlr.address) as cust_address,
        COALESCE(c.credit_limit, dlr.credit_limit, 0) as cust_credit_limit,
        COALESCE(c.outstanding_amount, 0) as cust_outstanding_amount,
        COALESCE(c.credit_status, 'ok') as cust_credit_status,
        COALESCE(c.is_active, dlr.is_active, FALSE) as cust_is_active,
        COALESCE(c.created_at, dlr.created_at, o.created_at) as cust_created_at,
        CASE WHEN dlr.id IS NOT NULL THEN 'dealer' ELSE 'shopkeeper' END as cust_type,
        dlr.dealer_code as cust_dealer_code,
        COALESCE(u.name, 'Unknown Salesman') as salesman_name,
        COALESCE(sd_user.name, sd_dealer.business_name, 'N/A') as supplier_dealer_name
    FROM orders o
    LEFT JOIN customers c ON c.id = o.customer_id AND c.deleted_at IS NULL
    LEFT JOIN dealers dlr ON dlr.id = o.customer_id AND dlr.deleted_at IS NULL
    LEFT JOIN users u ON u.id = o.salesman_id
    LEFT JOIN users sd_user ON sd_user.id = o.supplier_dealer_id
    LEFT JOIN dealers sd_dealer ON sd_dealer.id = o.supplier_dealer_id AND sd_dealer.deleted_at IS NULL
    WHERE o.id = %s AND o.deleted_at IS NULL
    """
    
    order_result = execute_query(order_query, (order_id,))
    if not order_result:
        return None
    
    raw_order = order_result[0]
    
    # Structure the response
    order = {
        'id': raw_order['id'],
        'order_number': raw_order['order_number'],
        'order_type': raw_order['order_type'],
        'delivery_date': raw_order['delivery_date'],
        'delivery_location': raw_order['delivery_location'],
        'payment_mode': raw_order['payment_mode'],
        'payment_status': raw_order['payment_status'],
        'order_status': raw_order['order_status'],
        'total_amount': raw_order['total_amount'],
        'remarks': raw_order['remarks'],
        'created_at': raw_order['created_at'],
        'updated_at': raw_order['updated_at'],
        'approved_by': raw_order['approved_by'],
        'approved_at': raw_order['approved_at'],
        'dispatched_at': raw_order['dispatched_at'],
        'delivered_at': raw_order['delivered_at'],
        'salesman_id': raw_order['salesman_id'],
        'customer_id': raw_order['customer_id'],
        'applied_scheme_id': raw_order['applied_scheme_id'],
        'free_quantity_given': float(raw_order['free_quantity_given'] or 0),
        'discount_amount_applied': float(raw_order['discount_amount_applied'] or 0),
        'customer': {
            'id': raw_order['cust_id'],
            'name': raw_order['cust_name'],
            'area': raw_order['cust_area'],
            'route': raw_order['cust_route'],
            'contact_person': raw_order['cust_contact_person'],
            'mobile': raw_order['cust_mobile'],
            'email': raw_order['cust_email'],
            'address': raw_order['cust_address'],
            'credit_limit': raw_order['cust_credit_limit'],
            'outstanding_amount': raw_order['cust_outstanding_amount'],
            'credit_status': raw_order['cust_credit_status'],
            'is_active': raw_order['cust_is_active'],
            'created_at': raw_order['cust_created_at'],
            'customer_type': raw_order['cust_type'],
            'dealer_code': raw_order['cust_dealer_code']
        },
        'salesman': {
            'id': raw_order['salesman_id'],
            'name': raw_order['salesman_name']
        },
        'supplier_dealer_id': raw_order['supplier_dealer_id'],
        'supplier_dealer': {
            'id': raw_order['supplier_dealer_id'],
            'name': raw_order['supplier_dealer_name']
        } if raw_order['supplier_dealer_id'] else None
    }
    
    order['items'] = get_order_items(order_id)
    
    return order

def get_order_items(order_id: str) -> List[Dict[str, Any]]:
    """Get items for an order"""
    items_query = "SELECT * FROM order_items WHERE order_id = %s ORDER BY created_at"
    items_result = execute_query(items_query, (order_id,))
    return items_result if items_result else []

def get_orders(
    salesman_id: Optional[str] = None,
    customer_id: Optional[str] = None,
    status: Optional[str] = None,
    payment_status: Optional[str] = None,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    search: Optional[str] = None,
    customer_type: Optional[str] = None,
    page: int = 1,
    limit: int = 50
) -> List[Dict[str, Any]]:
    """Get orders with filters (role-based)"""
    offset = (page - 1) * limit
    
    logger.info(f"Fetching orders with filters: salesman_id={salesman_id}, customer_id={customer_id}, status={status}, search={search}")

    query = """
    SELECT 
        o.id, o.order_number, o.order_type, o.order_status,
        o.payment_status, o.total_amount, o.created_at,
        COALESCE(c.name, dlr.business_name, 'Unknown Customer') as customer_name,
        COALESCE(u.name, 'Unknown Salesman') as salesman_name,
        CASE 
            WHEN dlr.id IS NOT NULL THEN 'dealer'
            ELSE 'shopkeeper'
        END as customer_type
    FROM orders o
    LEFT JOIN customers c ON c.id = o.customer_id AND c.deleted_at IS NULL
    LEFT JOIN dealers dlr ON dlr.id = o.customer_id AND dlr.deleted_at IS NULL
    LEFT JOIN users u ON u.id = o.salesman_id
    WHERE o.deleted_at IS NULL
    """

    params = []
    
    if salesman_id:
        query += " AND o.salesman_id = %s"
        params.append(salesman_id)
    
    if customer_id:
        query += " AND o.customer_id = %s"
        params.append(customer_id)
    
    if status:
        if ',' in status:
            statuses = [s.strip() for s in status.split(',')]
            query += " AND o.order_status IN %s"
            params.append(tuple(statuses))
        else:
            query += " AND o.order_status = %s"
            params.append(status)
    
    if payment_status:
        if ',' in payment_status:
            statuses = [s.strip() for s in payment_status.split(',')]
            query += " AND o.payment_status IN %s"
            params.append(tuple(statuses))
        else:
            query += " AND o.payment_status = %s"
            params.append(payment_status)
    
    if date_from:
        query += " AND DATE(o.created_at) >= %s"
        params.append(date_from)
    
    if date_to:
        query += " AND DATE(o.created_at) <= %s"
        params.append(date_to)
    
    if search:
        query += " AND (c.name ILIKE %s OR dlr.business_name ILIKE %s OR o.order_number ILIKE %s)"
        search_pattern = f"%{search}%"
        params.extend([search_pattern, search_pattern, search_pattern])

    if customer_type:
        if customer_type == 'dealer':
            query += " AND dlr.id IS NOT NULL"
        elif customer_type == 'shopkeeper':
            query += " AND dlr.id IS NULL AND c.id IS NOT NULL"
    
    query += " ORDER BY o.created_at DESC LIMIT %s OFFSET %s"
    params.extend([limit, offset])
    
    try:
        logger.debug(f"Executing query: {query} with params: {params}")
        result = execute_query(query, tuple(params))
        return result if result else []
    except Exception as e:
        logger.error(f"Error fetching orders: {str(e)}", exc_info=True)
        raise

def update_order_status(
    order_id: str,
    new_status: str,
    user_id: Optional[str] = None
) -> Optional[Dict[str, Any]]:
    """Update order status with role-based validation"""
    # Get current order
    order = get_order_by_id(order_id)
    if not order:
        raise ValueError("Order not found")
    
    current_status = order['order_status']
    
    # Validate status transition
    valid_transitions = {
        'draft': ['submitted', 'cancelled'],
        'submitted': ['approved', 'cancelled'],
        'approved': ['dispatched', 'cancelled'],
        'dispatched': ['delivered'],
        'delivered': [],
        'cancelled': []
    }
    
    if new_status not in valid_transitions.get(current_status, []):
        raise ValueError(f"Cannot transition from {current_status} to {new_status}")
    
    # Update order
    update_fields = ["order_status = %s"]
    params = [new_status]
    
    # Statuses that impact inventory
    old_is_impacting = current_status in STOCK_IMPACTING_STATUSES
    new_is_impacting = new_status in STOCK_IMPACTING_STATUSES

    # Handle stock restoration if moving from SIS to non-SIS
    if old_is_impacting and not new_is_impacting:
        from app.crud.product_crud import update_product_stock
        items = get_order_items(order_id)
        for item in items:
            update_product_stock(str(item['product_id']), float(item['quantity']))
    
    # Handle stock deduction if moving from non-SIS to SIS
    elif not old_is_impacting and new_is_impacting:
        from app.crud.product_crud import update_product_stock, check_stock_availability
        items = get_order_items(order_id)
        for item in items:
            # Validation
            stock_check = check_stock_availability(str(item['product_id']), float(item['quantity']))
            if not stock_check['available']:
                raise ValueError(f"Insufficient stock to move order to {new_status} for product {item['product_id']}")
            update_product_stock(str(item['product_id']), -float(item['quantity']))

    # Set timestamps based on status
    if new_status == 'approved':
        update_fields.append("approved_by = %s")
        update_fields.append("approved_at = NOW()")
        params.append(user_id)
    elif new_status == 'dispatched':
        update_fields.append("dispatched_at = NOW()")
    elif new_status == 'delivered':
        update_fields.append("delivered_at = NOW()")
    
    params.append(order_id)
    
    query = f"UPDATE orders SET {', '.join(update_fields)} WHERE id = %s RETURNING *"
    result = execute_query(query, tuple(params))
    
    if not result:
        return None
    
    return get_order_by_id(order_id)

def get_salesman_orders(salesman_id: str, page: int = 1, limit: int = 50) -> List[Dict[str, Any]]:
    """Get orders for specific salesman"""
    return get_orders(salesman_id=salesman_id, page=page, limit=limit)

def update_order(order_id: str, order_data: OrderUpdate) -> Optional[Dict[str, Any]]:
    """Update order details and items (draft orders only)"""
    # 1. Fetch current order
    current_order = get_order_by_id(order_id)
    if not current_order:
        raise ValueError("Order not found")
    
    # Allowed statuses for editing
    EDITABLE_STATUSES = {'draft', 'approved', 'dispatched'}
    if current_order['order_status'].lower() not in EDITABLE_STATUSES:
        raise ValueError(f"Orders in {current_order['order_status']} status cannot be edited.")
    
    # 2. Update flat fields
    update_fields = []
    params = []
    
    if order_data.customer_id is not None:
        if not validate_customer_or_dealer(str(order_data.customer_id)):
            raise ValueError("Customer not found")
        update_fields.append("customer_id = %s")
        params.append(str(order_data.customer_id))
        
    if order_data.order_type is not None:
        update_fields.append("order_type = %s")
        params.append(order_data.order_type)
        
    if order_data.delivery_date is not None:
        update_fields.append("delivery_date = %s")
        params.append(order_data.delivery_date)
        
    if order_data.delivery_location is not None:
        update_fields.append("delivery_location = %s")
        params.append(order_data.delivery_location)
        
    if order_data.payment_mode is not None:
        update_fields.append("payment_mode = %s")
        params.append(order_data.payment_mode)
        
    if order_data.remarks is not None:
        update_fields.append("remarks = %s")
        params.append(order_data.remarks)
        
    if order_data.payment_status is not None:
        update_fields.append("payment_status = %s")
        params.append(order_data.payment_status)

    if order_data.supplier_dealer_id is not None:
        # Validate supplier_dealer_id exists and is an active dealer (dealers are ONLY in dealers table)
        supplier_check = execute_query(
            """
            SELECT id 
            FROM dealers 
            WHERE id = %s 
            AND is_active = TRUE
            AND deleted_at IS NULL
            """,
            (str(order_data.supplier_dealer_id),)
        )
        if not supplier_check:
            raise ValueError(f"Supplier dealer not found or inactive: {order_data.supplier_dealer_id}")
        
        update_fields.append("supplier_dealer_id = %s")
        params.append(str(order_data.supplier_dealer_id))

    if order_data.status is not None:
        update_fields.append("order_status = %s")
        params.append(order_data.status)
        new_status = order_data.status.lower()
    else:
        new_status = current_order['order_status'].lower()

    old_status = current_order['order_status'].lower()
    old_is_impacting = old_status in STOCK_IMPACTING_STATUSES
    new_is_impacting = new_status in STOCK_IMPACTING_STATUSES

    # 3. Handle line items and stock adjustments if provided
    total_amount = Decimal(str(current_order['total_amount']))
    
    # 1. Map old items: {product_id: quantity}
    old_items_list = get_order_items(order_id)
    old_items_map = {str(item['product_id']): float(item['quantity']) for item in old_items_list}

    if order_data.items is not None:
        from app.crud.product_crud import update_product_stock, check_stock_availability
        
        # 2. Map new items and calculate totals
        new_total = Decimal('0')
        new_items_data = []
        new_items_map = {}
        
        for item in order_data.items:
            product = get_product_by_id(str(item.product_id))
            if not product:
                raise ValueError(f"Product {item.product_id} not found")
            
            rate = Decimal(str(product['price']))
            quantity = Decimal(str(item.quantity))
            line_total = rate * quantity
            new_total += line_total
            
            pid = str(item.product_id)
            new_items_map[pid] = new_items_map.get(pid, 0) + float(quantity)
            
            new_items_data.append({
                'product_id': pid,
                'product_name': product['name'],
                'quantity': quantity,
                'rate': rate,
                'line_total': line_total
            })
        
        # 3. Adjust stock based on status transition and items
        if not old_is_impacting and new_is_impacting:
            # Case 1: Was NOT impacting, NOW IS impacting -> Deduct all NEW
            for pid, qty in new_items_map.items():
                stock_check = check_stock_availability(pid, qty)
                if not stock_check['available']:
                    raise ValueError(f"Insufficient stock for product {pid}")
                update_product_stock(pid, -qty)
        
        elif old_is_impacting and not new_is_impacting:
            # Case 2: WAS impacting, NOW IS NOT impacting -> Restore all OLD
            for pid, qty in old_items_map.items():
                update_product_stock(pid, qty)
        
        elif old_is_impacting and new_is_impacting:
            # Case 3: WAS impacting, STILL IS impacting -> Diff logic
            all_pids = set(old_items_map.keys()) | set(new_items_map.keys())
            for pid in all_pids:
                old_qty = old_items_map.get(pid, 0)
                new_qty = new_items_map.get(pid, 0)
                diff = new_qty - old_qty
                if diff > 0:
                    stock_check = check_stock_availability(pid, diff)
                    if not stock_check['available']:
                        raise ValueError(f"Insufficient stock for product {pid}")
                    update_product_stock(pid, -diff)
                elif diff < 0:
                    update_product_stock(pid, abs(diff))
        
        # Otherwise (not impacting -> not impacting): Nothing to do stock-wise

        total_amount = new_total
        
        # 4. Update the items in DB
        execute_query("DELETE FROM order_items WHERE order_id = %s", (order_id,))
        for item_data in new_items_data:
            item_query = """
            INSERT INTO order_items (
                order_id, product_id, product_name, quantity, rate, line_total
            )
            VALUES (%s, %s, %s, %s, %s, %s)
            """
            execute_query(item_query, (
                order_id,
                item_data['product_id'],
                item_data['product_name'],
                item_data['quantity'],
                item_data['rate'],
                item_data['line_total']
            ))

    else:
        # Items were not provided in update, but status might have changed
        if not old_is_impacting and new_is_impacting:
            # Case 4: Status change only, from non-impact to impact -> Deduct all current items
            from app.crud.product_crud import update_product_stock, check_stock_availability
            for pid, qty in old_items_map.items():
                stock_check = check_stock_availability(pid, qty)
                if not stock_check['available']:
                    raise ValueError(f"Insufficient stock for product {pid}")
                update_product_stock(pid, -qty)
        elif old_is_impacting and not new_is_impacting:
            # Case 5: Status change only, from impact to non-impact -> Restore all current items
            from app.crud.product_crud import update_product_stock
            for pid, qty in old_items_map.items():
                update_product_stock(pid, qty)

    # Add total_amount to update
    update_fields.append("total_amount = %s")
    params.append(total_amount)
    
    # Update updated_at
    update_fields.append("updated_at = NOW()")
    
    # 4. Final UPDATE
    if update_fields:
        params.append(order_id)
        update_query = f"UPDATE orders SET {', '.join(update_fields)} WHERE id = %s"
        execute_query(update_query, tuple(params))
        
    return get_order_by_id(order_id)

def delete_order(order_id: str, user_id: str) -> bool:
    """Soft delete order"""
    # Check if order exists and is in draft status
    order = get_order_by_id(order_id)
    if not order:
        raise ValueError("Order not found")
    
    if order['order_status'] != 'draft':
        raise ValueError("Only draft orders can be deleted. Please cancel the order instead.")
    
    # Restore stock before soft deletion ONLY if current status is impacting
    if order['order_status'].lower() in STOCK_IMPACTING_STATUSES:
        from app.crud.product_crud import update_product_stock
        items = get_order_items(order_id)
        for item in items:
            update_product_stock(str(item['product_id']), float(item['quantity']))

    query = """
    UPDATE orders 
    SET deleted_at = NOW(), 
        deleted_by = %s,
        order_status = 'cancelled'
    WHERE id = %s AND deleted_at IS NULL
    """
    execute_query(query, (user_id, order_id))
    return True
