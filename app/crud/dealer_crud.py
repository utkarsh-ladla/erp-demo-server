import csv
import io
from datetime import date, datetime
from typing import Any, Dict, List, Optional
from uuid import UUID

from app.core.database import execute_query
from app.schemas.dealer_schema import DealerOrderCreate, DealerPaymentEntryCreate


def get_dealer_me(user_id: str) -> Optional[Dict[str, Any]]:
    rows = execute_query("SELECT id, name, email, role, dealer_code FROM users WHERE id = %s", (user_id,))
    return rows[0] if rows else None


def get_all_dealers(search: Optional[str] = None) -> List[Dict[str, Any]]:
    """Fetch all dealers for admin selection."""
    query = "SELECT id, business_name as name, dealer_code FROM dealers WHERE is_active = TRUE"
    params = []
    
    if search:
        query += " AND (business_name ILIKE %s OR dealer_code ILIKE %s)"
        search_pattern = f"%{search}%"
        params.extend([search_pattern, search_pattern])
        
    query += " ORDER BY created_at DESC"
    return execute_query(query, tuple(params))


def list_dealer_products() -> List[Dict[str, Any]]:
    rows = execute_query("SELECT id, name, code, category, unit, price::float FROM products WHERE is_active = TRUE AND is_deleted = FALSE ORDER BY name")
    return rows or []


# Statuses that impact product inventory for dealers
DEALER_STOCK_IMPACTING_STATUSES = {'Approved', 'Dispatched', 'Delivered'}

def create_dealer_order(dealer_code: str, payload: DealerOrderCreate) -> Optional[Dict[str, Any]]:
    seq = execute_query("SELECT nextval('dealer_order_number_seq')")
    number = f"DLR-{seq[0]['nextval']:05d}" if seq else "DLR-00001"
    
    # Check if status exists in payload (for future-proofing)
    status = getattr(payload, 'status', 'Pending')
    is_impacting = status in DEALER_STOCK_IMPACTING_STATUSES

    product = execute_query("SELECT id, name, price::float FROM products WHERE id = %s AND is_active = TRUE AND is_deleted = FALSE", (str(payload.productId),))
    if not product:
        return None
    
    # Check stock if status is impacting
    if is_impacting:
        from app.crud.product_crud import check_stock_availability
        stock_check = check_stock_availability(str(payload.productId), float(payload.quantity))
        if not stock_check['available']:
            raise ValueError(stock_check['message'])

    unit_price = product[0]["price"]
    total = unit_price * payload.quantity
    
    # --- Scheme Application Logic ---
    applied_scheme_id = None
    free_quantity_given = 0
    discount_amount_applied = 0
    
    # Find active schemes for this product or all products
    scheme_query = """
    SELECT * FROM dealer_schemes 
    WHERE is_active = TRUE 
    AND (product_id = %s OR product_id IS NULL)
    AND CURRENT_DATE BETWEEN valid_from AND valid_to
    ORDER BY created_at DESC
    """
    schemes = execute_query(scheme_query, (str(payload.productId),))
    
    if schemes:
        for scheme in schemes:
            if scheme['scheme_type'] == 'Quantity':
                if payload.quantity >= float(scheme['min_quantity'] or 0):
                    # Example: Buy 100 get 5 free.
                    free_quantity_given = float(scheme['free_quantity'] or 0)
                    applied_scheme_id = scheme['id']
                    break # Apply only one scheme
            elif scheme['scheme_type'] == 'Discount':
                if total >= float(scheme['min_order_value'] or 0):
                    discount_amount_applied = total * (float(scheme['discount_percentage'] or 0) / 100.0)
                    total -= discount_amount_applied
                    applied_scheme_id = scheme['id']
                    break
    
    rows = execute_query(
        """
        INSERT INTO dealer_orders (
            order_number, dealer_code, product_id, quantity, unit_price, total_amount, status,
            applied_scheme_id, free_quantity_given, discount_amount_applied
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        RETURNING id, order_number AS "orderNumber", dealer_code AS "dealerCode", product_id AS "productId", quantity,
                  unit_price AS "unitPrice", total_amount AS "totalAmount", status, created_at,
                  applied_scheme_id AS "appliedSchemeId", free_quantity_given AS "freeQuantityGiven",
                  discount_amount_applied AS "discountAmountApplied"
        """,
        (
            number, dealer_code, str(payload.productId), payload.quantity, unit_price, total, status,
            applied_scheme_id, free_quantity_given, discount_amount_applied
        ),
    )
    if not rows:
        return None
    
    # Deduct stock if impacting
    if is_impacting:
        from app.crud.product_crud import update_product_stock
        update_product_stock(str(payload.productId), -float(payload.quantity))

    rows[0]["productName"] = product[0]["name"]
    return rows[0]


def update_dealer_order_status(order_id: str, status: str) -> Optional[Dict[str, Any]]:
    # Get current order status
    current_order = execute_query("SELECT status, product_id, quantity FROM dealer_orders WHERE id = %s", (order_id,))
    if not current_order:
        return None
    
    old_status = current_order[0]['status']
    old_is_impacting = old_status in DEALER_STOCK_IMPACTING_STATUSES
    new_is_impacting = status in DEALER_STOCK_IMPACTING_STATUSES
    
    product_id = str(current_order[0]['product_id'])
    quantity = float(current_order[0]['quantity'])

    # Handle inventory changes based on status transition
    if not old_is_impacting and new_is_impacting:
        # pending -> approved: Deduct stock
        from app.crud.product_crud import update_product_stock, check_stock_availability
        stock_check = check_stock_availability(product_id, quantity)
        if not stock_check['available']:
            raise ValueError(stock_check['message'])
        update_product_stock(product_id, -quantity)
    elif old_is_impacting and not new_is_impacting:
        # approved -> cancelled/draft: Restore stock
        from app.crud.product_crud import update_product_stock
        update_product_stock(product_id, quantity)

    rows = execute_query(
        """
        UPDATE dealer_orders 
        SET status = %s, updated_at = CURRENT_TIMESTAMP 
        WHERE id = %s 
        RETURNING id, order_number AS "orderNumber", dealer_code AS "dealerCode", product_id AS "productId", 
                  quantity, unit_price AS "unitPrice", total_amount AS "totalAmount", status, created_at
        """,
        (status, order_id),
    )
    if not rows:
        return None
        
    # Fetch product name for response
    product = execute_query("SELECT name FROM products WHERE id = %s", (str(rows[0]["productId"]),))
    if product:
        rows[0]["productName"] = product[0]["name"]
        
    return rows[0]


def list_dealer_orders(dealer_code: str, from_date: Optional[date], to_date: Optional[date], status: Optional[str], page: int = 1, limit: int = 10) -> List[Dict[str, Any]]:
    offset = (page - 1) * limit
    query = """
    SELECT o.id, o.order_number AS "orderNumber", o.dealer_code AS "dealerCode", d.business_name AS "dealerName", 
           d.address AS "dealerAddress", d.mobile AS "dealerMobile", o.product_id AS "productId", p.name AS "productName",
           o.quantity, o.unit_price AS "unitPrice", o.total_amount AS "totalAmount", o.status, o.created_at
    FROM dealer_orders o
    JOIN products p ON p.id = o.product_id
    LEFT JOIN dealers d ON d.dealer_code = o.dealer_code
    WHERE o.dealer_code = %s
    """
    params: List[Any] = [dealer_code]
    if from_date:
        query += " AND o.created_at::date >= %s"
        params.append(from_date)
    if to_date:
        query += " AND o.created_at::date <= %s"
        params.append(to_date)
    if status:
        query += " AND o.status = %s"
        params.append(status)
    query += " ORDER BY o.created_at DESC LIMIT %s OFFSET %s"
    params.extend([limit, offset])
    rows = execute_query(query, tuple(params))
    return rows or []


def get_dealer_order(order_id: str, dealer_code: str) -> Optional[Dict[str, Any]]:
    rows = execute_query(
        """
        SELECT o.id, o.order_number AS "orderNumber", o.dealer_code AS "dealerCode", d.business_name AS "dealerName", 
               d.address AS "dealerAddress", d.mobile AS "dealerMobile", o.product_id AS "productId", p.name AS "productName",
               o.quantity, o.unit_price AS "unitPrice", o.total_amount AS "totalAmount", o.status, o.created_at
        FROM dealer_orders o
        JOIN products p ON p.id = o.product_id
        LEFT JOIN dealers d ON d.dealer_code = o.dealer_code
        WHERE o.id = %s AND o.dealer_code = %s
        """,
        (order_id, dealer_code),
    )
    return rows[0] if rows else None


def outstanding_summary(dealer_code: str) -> Dict[str, Any]:
    # 1. Total Order Value (excluding Cancelled)
    orders_total = execute_query(
        "SELECT COALESCE(SUM(total_amount), 0)::float AS total FROM dealer_orders WHERE dealer_code = %s AND status != 'Cancelled'", 
        (dealer_code,)
    )
    total_due = orders_total[0]["total"] if orders_total else 0.0

    # 2. Total Approved Payments
    payments_total = execute_query(
        "SELECT COALESCE(SUM(amount), 0)::float AS total FROM dealer_payment_entries WHERE dealer_code = %s AND status = 'Approved'",
        (dealer_code,)
    )
    total_paid = payments_total[0]["total"] if payments_total else 0.0

    # 3. Calculate Outstanding
    current_outstanding = total_due - total_paid

    # 4. Get Last Payment Details
    last_payment = execute_query(
        """
        SELECT amount::float AS amount, created_at::date AS date, mode, reference_no AS "referenceNo"
        FROM dealer_payment_entries
        WHERE dealer_code = %s AND status = 'Approved'
        ORDER BY created_at DESC LIMIT 1
        """,
        (dealer_code,),
    )
    
    return {
        "currentOutstanding": max(0.0, current_outstanding), # Ensure non-negative? Or allow negative if overpaid? usually outstanding is > 0. Let's keep it simple.
        # Actually user might overpay (Credit). But usually "Outstanding" means what they owe. 
        # If result is negative, it means they have credit. 
        # Let's just return the raw math. If -500, they have 500 credit.
        "currentOutstanding": current_outstanding, 
        "lastPayment": last_payment[0] if last_payment else None,
    }


def create_payment_entry(dealer_code: str, payload: DealerPaymentEntryCreate) -> Optional[Dict[str, Any]]:
    rows = execute_query(
        """
        INSERT INTO dealer_payment_entries (dealer_code, amount, mode, reference_no)
        VALUES (%s, %s, %s, %s)
        RETURNING id, amount::float AS amount, mode, reference_no AS "referenceNo", status, created_at
        """,
        (dealer_code, payload.amount, payload.mode.value, payload.referenceNo),
    )
    return rows[0] if rows else None


def list_payment_entries(dealer_code: str, page: int = 1, limit: int = 10) -> List[Dict[str, Any]]:
    offset = (page - 1) * limit
    rows = execute_query(
        """
        SELECT id, amount::float AS amount, mode, reference_no AS \"referenceNo\", status, created_at 
        FROM dealer_payment_entries 
        WHERE dealer_code = %s 
        ORDER BY created_at DESC 
        LIMIT %s OFFSET %s
        """,
        (dealer_code, limit, offset),
    )
    return rows or []


def admin_update_payment_status(record_id: str, status: str) -> Optional[Dict[str, Any]]:
    rows = execute_query(
        "UPDATE dealer_payment_entries SET status = %s, updated_at = CURRENT_TIMESTAMP WHERE id = %s RETURNING id, amount::float AS amount, mode, reference_no AS \"referenceNo\", status, created_at",
        (status, record_id),
    )
    return rows[0] if rows else None


def create_scheme(payload: Any) -> Optional[Dict[str, Any]]:
    query = """
    INSERT INTO dealer_schemes (
        title, details, valid_from, valid_to, scheme_type, product_id,
        min_quantity, free_quantity, min_order_value, discount_percentage,
        target_quantity, reward_incentive, is_active
    )
    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
    RETURNING *
    """
    params = (
        payload.title, payload.details, payload.validFrom, payload.validTo,
        payload.scheme_type, str(payload.product_id) if payload.product_id else None,
        payload.min_quantity, payload.free_quantity, payload.min_order_value,
        payload.discount_percentage, payload.target_quantity, payload.reward_incentive,
        payload.is_active
    )
    rows = execute_query(query, params)
    return rows[0] if rows else None


def list_schemes(active: bool = False) -> List[Dict[str, Any]]:
    query = """
    SELECT s.*, p.name AS "productName"
    FROM dealer_schemes s
    LEFT JOIN products p ON p.id = s.product_id
    """
    params: List[Any] = []
    if active:
        query += " WHERE s.is_active = TRUE AND CURRENT_DATE BETWEEN s.valid_from AND s.valid_to"
    
    query += " ORDER BY s.valid_from DESC"
    rows = execute_query(query, tuple(params))
    
    # Normalize keys for frontend
    if rows:
        for row in rows:
            row["validFrom"] = row.pop("valid_from")
            row["validTo"] = row.pop("valid_to")
    
    return rows or []


def delete_scheme(scheme_id: str) -> bool:
    execute_query("DELETE FROM dealer_schemes WHERE id = %s", (scheme_id,))
    return True


def get_dealer_target_progress(dealer_code: str, scheme_id: str) -> Dict[str, Any]:
    """
    Calculate progress of a dealer towards a specific target-based scheme.
    """
    scheme = execute_query("SELECT * FROM dealer_schemes WHERE id = %s", (scheme_id,))
    if not scheme or scheme[0]['scheme_type'] != 'Target':
        return {"error": "Invalid scheme"}
    
    s = scheme[0]
    product_id = str(s['product_id']) if s['product_id'] else None
    
    # Sum up quantities from dealer_orders and main orders
    # Filter by dealer_code, product_id (if specified), and date range
    
    # 1. From dealer_orders
    dealer_orders_query = """
    SELECT COALESCE(SUM(quantity), 0)::float as total 
    FROM dealer_orders 
    WHERE dealer_code = %s 
    AND status != 'Cancelled'
    AND created_at::date BETWEEN %s AND %s
    """
    dealer_orders_params = [dealer_code, s['valid_from'], s['valid_to']]
    
    if product_id:
        dealer_orders_query += " AND product_id = %s"
        dealer_orders_params.append(product_id)
    
    dealer_res = execute_query(dealer_orders_query, tuple(dealer_orders_params))
    total_qty = dealer_res[0]['total'] if dealer_res else 0.0
    
    # 2. From main orders table
    # Resolve dealer_code to user_id first
    user_res = execute_query("SELECT id FROM users WHERE dealer_code = %s", (dealer_code,))
    if user_res:
        user_id = str(user_res[0]['id'])
        orders_query = """
        SELECT COALESCE(SUM(oi.quantity), 0)::float as total
        FROM orders o
        JOIN order_items oi ON oi.order_id = o.id
        WHERE o.customer_id = %s
        AND o.order_status NOT IN ('cancelled', 'draft')
        AND o.created_at::date BETWEEN %s AND %s
        """
        orders_params = [user_id, s['valid_from'], s['valid_to']]
        
        if product_id:
            orders_query += " AND oi.product_id = %s"
            orders_params.append(product_id)
        
        orders_res = execute_query(orders_query, tuple(orders_params))
        total_qty += orders_res[0]['total'] if orders_res else 0.0
    
    target = float(s['target_quantity'] or 0)
    achievement_pct = (total_qty / target * 100) if target > 0 else 0
    
    return {
        "scheme_id": scheme_id,
        "title": s['title'],
        "target_quantity": target,
        "achieved_quantity": total_qty,
        "remaining_quantity": max(0, target - total_qty),
        "achievement_percentage": round(achievement_pct, 2),
        "reward_incentive": float(s['reward_incentive'] or 0),
        "is_completed": total_qty >= target
    }


def dealer_income_total(from_date: Optional[date], to_date: Optional[date]) -> float:
    query = "SELECT COALESCE(SUM(total_amount), 0)::float AS total FROM dealer_orders WHERE status = 'Delivered'"
    params: List[Any] = []
    if from_date:
        query += " AND created_at::date >= %s"
        params.append(from_date)
    if to_date:
        query += " AND created_at::date <= %s"
        params.append(to_date)
    rows = execute_query(query, tuple(params))
    return rows[0]["total"] if rows else 0.0


def to_csv_bytes(rows: List[Dict[str, Any]]) -> bytes:
    if not rows:
        return b""
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=list(rows[0].keys()))
    w.writeheader()
    w.writerows(rows)
    return buf.getvalue().encode("utf-8")


def create_dealer(dealer_data: Any) -> Optional[Dict[str, Any]]:
    """
    Create a new dealer.
    Uses 'dealers' table.
    """
    # Generate Dealer Code
    try:
        seq = execute_query("SELECT nextval('dealer_code_seq')")
        code = f"DLR-{seq[0]['nextval']:05d}"
    except Exception as e:
        code = f"DLR-{datetime.now().strftime('%Y%m%d%H%M%S')}"

    # 1. Create Dealer
    dealer_query = """
    INSERT INTO dealers (
        dealer_code, business_name, owner_name, mobile, email, address, area, 
        credit_limit, salesman_id, telecaller_id, is_active
    )
    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
    RETURNING id, dealer_code, business_name, owner_name, mobile, email, address, area, credit_limit, is_active
    """
    
    dealer_params = (
        code,
        dealer_data.name,
        dealer_data.contact_person or dealer_data.name,
        dealer_data.mobile,
        dealer_data.email,
        dealer_data.address,
        dealer_data.area,
        dealer_data.credit_limit or 0,
        str(dealer_data.salesman_id) if dealer_data.salesman_id else None,
        str(dealer_data.telecaller_id) if dealer_data.telecaller_id else None,
        True
    )
    
    try:
        dealer_res = execute_query(dealer_query, dealer_params)
        if not dealer_res:
            return None
        
        return {
            "dealer": dealer_res[0]
        }
        
    except Exception as e:
        print(f"Error creating dealer: {e}")
        raise e


