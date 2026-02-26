from app.core.database import execute_query
from app.schemas.dashboard_schema import WidgetCreate, WidgetUpdate
from typing import List, Dict, Any, Optional
from psycopg2.extras import Json

def create_widget(widget: WidgetCreate, user_id: str) -> Optional[Dict[str, Any]]:
    """
    Create a new dashboard widget
    """
    query = """
    INSERT INTO dashboard_widgets (name, type, config, position, created_by)
    VALUES (%s, %s, %s, %s, %s)
    RETURNING *;
    """
    params = (
        widget.name,
        widget.type,
        Json(widget.config),
        widget.position,
        user_id
    )
    result = execute_query(query, params)
    return result[0] if result else None

def get_all_widgets(user_id: Optional[str] = None) -> List[Dict[str, Any]]:
    """
    Get all widgets, optionally filtered by user
    """
    if user_id:
        query = """
        SELECT * FROM dashboard_widgets 
        WHERE created_by = %s AND is_active = true
        ORDER BY position ASC, created_at DESC
        """
        return execute_query(query, (user_id,)) or []
    else:
        query = """
        SELECT * FROM dashboard_widgets 
        WHERE is_active = true
        ORDER BY position ASC, created_at DESC
        """
        return execute_query(query) or []

def get_widget_by_id(widget_id: str) -> Optional[Dict[str, Any]]:
    """
    Get a specific widget by ID
    """
    query = "SELECT * FROM dashboard_widgets WHERE id = %s AND is_active = true"
    result = execute_query(query, (widget_id,))
    return result[0] if result else None

def update_widget(widget_id: str, widget: WidgetUpdate) -> Optional[Dict[str, Any]]:
    """
    Update a widget
    """
    # Build dynamic update query based on provided fields
    update_fields = []
    params = []
    
    if widget.name is not None:
        update_fields.append("name = %s")
        params.append(widget.name)
    
    if widget.type is not None:
        update_fields.append("type = %s")
        params.append(widget.type)
    
    if widget.config is not None:
        update_fields.append("config = %s")
        params.append(Json(widget.config))
    
    if widget.position is not None:
        update_fields.append("position = %s")
        params.append(widget.position)
    
    if widget.is_active is not None:
        update_fields.append("is_active = %s")
        params.append(widget.is_active)
    
    if not update_fields:
        return get_widget_by_id(widget_id)
    
    update_fields.append("updated_at = CURRENT_TIMESTAMP")
    params.append(widget_id)
    
    query = f"""
    UPDATE dashboard_widgets 
    SET {', '.join(update_fields)}
    WHERE id = %s
    RETURNING *;
    """
    
    result = execute_query(query, tuple(params))
    return result[0] if result else None

def delete_widget(widget_id: str, user_id: str) -> bool:
    """
    Soft delete a widget
    """
    query = """
    UPDATE dashboard_widgets 
    SET is_active = false, updated_at = CURRENT_TIMESTAMP
    WHERE id = %s AND created_by = %s
    RETURNING id;
    """
    result = execute_query(query, (widget_id, user_id))
    return True if result else False


# ============================================
# DASHBOARD ANALYTICS - Real-time Data
# ============================================

def get_dashboard_overview() -> Dict[str, Any]:
    """
    Get overall dashboard metrics from all modules
    """
    # Sales metrics (Corrected Statuses: Pending, Draft, Approved, Dispatched, Delivered, Cancelled)
    sales_query = """
    WITH all_sales AS (
        SELECT total_amount, LOWER(order_status) as status, LOWER(payment_status) as payment_status, created_at, deleted_at FROM orders
        UNION ALL
        SELECT total_amount, LOWER(status) as status, 'unpaid' as payment_status, created_at, NULL as deleted_at FROM dealer_orders
    )
    SELECT 
        COUNT(*) as total_orders,
        COALESCE(SUM(total_amount), 0) as total_revenue,
        COUNT(CASE WHEN status IN ('pending', 'draft', 'submitted') THEN 1 END) as pending_orders,
        COUNT(CASE WHEN payment_status = 'unpaid' AND status != 'cancelled' THEN 1 END) as unpaid_orders
    FROM all_sales
    WHERE (created_at AT TIME ZONE 'UTC' AT TIME ZONE 'Asia/Kolkata')::date >= CURRENT_DATE - INTERVAL '30 days' 
    AND deleted_at IS NULL
    """
    sales_data = execute_query(sales_query)
    
    # Production metrics
    production_query = """
    SELECT 
        COUNT(*) as total_entries,
        COALESCE(SUM(quantity), 0) as total_production,
        COUNT(DISTINCT date) as production_days
    FROM production_entries
    WHERE created_at >= CURRENT_DATE - INTERVAL '30 days'
    """
    production_data = execute_query(production_query)
    
    # Stock metrics
    stock_query = """
    SELECT 
        COUNT(*) as total_products,
        COUNT(CASE WHEN stock_quantity < min_stock_level THEN 1 END) as low_stock_items,
        COALESCE(SUM(stock_quantity * price), 0) as inventory_value
    FROM products
    WHERE is_deleted = FALSE
    """
    stock_data = execute_query(stock_query)
    
    # Transport metrics
    transport_query = """
    SELECT 
        COUNT(*) as total_trips,
        COUNT(CASE WHEN LOWER(status) = 'in_transit' THEN 1 END) as active_trips,
        COUNT(CASE WHEN LOWER(status) = 'delivered' THEN 1 END) as completed_trips,
        COALESCE((
            SELECT SUM(amount) 
            FROM trip_expenses 
            WHERE created_at >= CURRENT_DATE - INTERVAL '30 days'
        ), 0) as total_expenses
    FROM trips
    WHERE created_at >= CURRENT_DATE - INTERVAL '30 days'
    """
    transport_data = execute_query(transport_query)
    
    return {
        "sales": sales_data[0] if sales_data else {},
        "production": production_data[0] if production_data else {},
        "stock": stock_data[0] if stock_data else {},
        "transport": transport_data[0] if transport_data else {}
    }

def get_sales_analytics(days: int = 30) -> Dict[str, Any]:
    """
    Get detailed sales analytics
    """
    # Revenue trend (IST)
    trend_query = """
    WITH all_sales AS (
        SELECT total_amount, created_at, deleted_at FROM orders
        UNION ALL
        SELECT total_amount, created_at, NULL as deleted_at FROM dealer_orders
    )
    SELECT 
        (created_at AT TIME ZONE 'UTC' AT TIME ZONE 'Asia/Kolkata')::date as date,
        COUNT(*) as orders,
        COALESCE(SUM(total_amount), 0) as revenue
    FROM all_sales
    WHERE (created_at AT TIME ZONE 'UTC' AT TIME ZONE 'Asia/Kolkata')::date >= CURRENT_DATE - INTERVAL '%s days' 
    AND deleted_at IS NULL
    GROUP BY (created_at AT TIME ZONE 'UTC' AT TIME ZONE 'Asia/Kolkata')::date
    ORDER BY date DESC
    """
    trend_data = execute_query(trend_query, (days,))
    
    # Top customers
    customers_query = """
    WITH combined_customers AS (
        SELECT 
            COALESCE(c.name, dlr.business_name, 'Unknown') as customer_name,
            o.total_amount,
            o.created_at,
            o.deleted_at
        FROM orders o
        LEFT JOIN customers c ON c.id = o.customer_id AND c.deleted_at IS NULL
        LEFT JOIN dealers dlr ON dlr.id = o.customer_id AND dlr.deleted_at IS NULL
        WHERE o.deleted_at IS NULL
        
        UNION ALL
        
        SELECT 
            dlr.business_name as customer_name,
            dor.total_amount,
            dor.created_at,
            NULL as deleted_at
        FROM dealer_orders dor
        LEFT JOIN dealers dlr ON dlr.dealer_code = dor.dealer_code
    )
    SELECT 
        customer_name,
        COUNT(*) as order_count,
        COALESCE(SUM(total_amount), 0) as total_spent
    FROM combined_customers
    WHERE (created_at AT TIME ZONE 'UTC' AT TIME ZONE 'Asia/Kolkata')::date >= CURRENT_DATE - INTERVAL '%s days' 
    AND deleted_at IS NULL
    GROUP BY customer_name
    ORDER BY total_spent DESC
    LIMIT 10
    """
    customers_data = execute_query(customers_query, (days,))
    
    # Status breakdown
    status_query = """
    WITH all_statuses AS (
        SELECT LOWER(order_status) as status, created_at, deleted_at FROM orders
        UNION ALL
        SELECT LOWER(status) as status, created_at, NULL as deleted_at FROM dealer_orders
    )
    SELECT 
        status,
        COUNT(*) as count
    FROM all_statuses
    WHERE (created_at AT TIME ZONE 'UTC' AT TIME ZONE 'Asia/Kolkata')::date >= CURRENT_DATE - INTERVAL '%s days' 
    AND deleted_at IS NULL
    GROUP BY status
    """
    status_data = execute_query(status_query, (days,))
    
    return {
        "trend": trend_data or [],
        "top_customers": customers_data or [],
        "status_breakdown": status_data or []
    }

def get_production_analytics(days: int = 30) -> Dict[str, Any]:
    """
    Get detailed production analytics
    """
    # Production trend
    trend_query = """
    SELECT 
        DATE(date) as date,
        COUNT(*) as entries,
        COALESCE(SUM(quantity), 0) as total_quantity
    FROM production_entries
    WHERE date >= CURRENT_DATE - INTERVAL '%s days'
    GROUP BY DATE(date)
    ORDER BY date DESC
    """
    trend_data = execute_query(trend_query, (days,))
    
    # Shift breakdown
    shift_query = """
    SELECT 
        shift,
        COUNT(*) as count,
        COALESCE(SUM(quantity), 0) as total_quantity
    FROM production_entries
    WHERE date >= CURRENT_DATE - INTERVAL '%s days'
    GROUP BY shift
    """
    shift_data = execute_query(shift_query, (days,))
    
    # Top products
    products_query = """
    SELECT 
        p.name as product_name,
        COUNT(*) as entry_count,
        COALESCE(SUM(pe.quantity), 0) as total_produced
    FROM production_entries pe
    JOIN products p ON pe.product_id = p.id
    WHERE pe.date >= CURRENT_DATE - INTERVAL '%s days'
    GROUP BY p.name
    ORDER BY total_produced DESC
    LIMIT 10
    """
    products_data = execute_query(products_query, (days,))
    
    return {
        "trend": trend_data or [],
        "shift_breakdown": shift_data or [],
        "top_products": products_data or []
    }

def get_stock_analytics() -> Dict[str, Any]:
    """
    Get detailed stock analytics
    """
    # Low stock alerts
    low_stock_query = """
    SELECT 
        code,
        name,
        stock_quantity,
        min_stock_level,
        price,
        category
    FROM products
    WHERE stock_quantity < min_stock_level AND is_deleted = FALSE
    ORDER BY (min_stock_level - stock_quantity) DESC
    LIMIT 20
    """
    low_stock_data = execute_query(low_stock_query)
    
    # Category breakdown
    category_query = """
    SELECT 
        category,
        COUNT(*) as product_count,
        COALESCE(SUM(stock_quantity), 0) as total_quantity,
        COALESCE(SUM(stock_quantity * price), 0) as category_value
    FROM products
    WHERE is_deleted = FALSE
    GROUP BY category
    ORDER BY category_value DESC
    """
    category_data = execute_query(category_query)
    
    return {
        "low_stock_alerts": low_stock_data or [],
        "category_breakdown": category_data or []
    }
