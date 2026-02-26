from fastapi import APIRouter, HTTPException, status, Depends, Query
from app.schemas.sales_schema import (
    CustomerCreate, CustomerUpdate, CustomerResponse,
    ProductCreate, ProductUpdate, ProductResponse,
    OrderCreate, OrderUpdate, OrderStatusUpdate, OrderResponse, OrderListItem
)
from app.crud.customer_crud import (
    create_customer, get_customer_by_id, get_all_customers, update_customer, delete_customer
)
from app.crud.product_crud import (
    create_product, get_product_by_id, get_all_products, 
    update_product, check_stock_availability, delete_product
)
from app.crud.order_crud import (
    create_order, get_order_by_id, get_orders, 
    update_order_status, get_salesman_orders, delete_order, update_order
)
from app.middlewares.auth_middleware import (
    get_current_user, require_role, require_super_admin, require_admin
)
from typing import Optional, List

router = APIRouter(
    prefix="/sales",
    tags=["Sales"]
)

# ============================================
# CUSTOMER ENDPOINTS
# ============================================

@router.post("/customers", response_model=CustomerResponse)
def create_customer_endpoint(
    customer: CustomerCreate,
    current_user = Depends(require_admin)
):
    """
    Create new customer (Admin/Office Admin only)
    """
    try:
        result = create_customer(customer)
        if not result:
            raise HTTPException(status_code=500, detail="Failed to create customer")
        return result
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@router.get("/customers", response_model=List[CustomerResponse])
def list_customers(
    search: Optional[str] = Query(None),
    area: Optional[str] = Query(None),
    route: Optional[str] = Query(None),
    current_user = Depends(get_current_user)
):
    """
    List all customers with optional search and filters
    """
    # If dealer, they can only see themselves (search by their own ID/Name)
    if current_user['role'] == 'dealer':
        search = current_user['name'] # or just filter by ID in CRUD if possible
        
    customers = get_all_customers(search, area, route)
    
    if current_user['role'] == 'dealer':
        # Filter strictly by dealer_id to be sure
        dealer_id = current_user.get('dealer_id')
        customers = [c for c in customers if str(c['id']) == str(dealer_id)]
        
    return customers


@router.get("/customers/{customer_id}", response_model=CustomerResponse)
def get_customer(
    customer_id: str,
    current_user = Depends(get_current_user)
):
    """
    Get customer details by ID
    """
    customer = get_customer_by_id(customer_id)
    if not customer:
        raise HTTPException(status_code=404, detail="Customer not found")
    return customer

@router.put("/customers/{customer_id}", response_model=CustomerResponse)
def update_customer_endpoint(
    customer_id: str,
    customer: CustomerUpdate,
    current_user = Depends(require_admin)
):
    """
    Update customer (Admin/Office Admin only)
    """
    result = update_customer(customer_id, customer)
    if not result:
        raise HTTPException(status_code=404, detail="Customer not found")
    return result

@router.delete("/customers/{customer_id}")
def delete_customer_endpoint(
    customer_id: str,
    current_user = Depends(require_super_admin)
):
    """
    Soft delete customer (Super Admin only)
    """
    success = delete_customer(customer_id, str(current_user['id']))
    if not success:
        raise HTTPException(status_code=404, detail="Customer or Dealer not found")
    return {"message": "Customer/Dealer deleted successfully"}

# ============================================
# PRODUCT ENDPOINTS
# ============================================

@router.post("/products", response_model=ProductResponse)
def create_product_endpoint(
    product: ProductCreate,
    current_user = Depends(require_super_admin)
):
    """
    Create new product (Super Admin only)
    """
    try:
        result = create_product(product)
        if not result:
            raise HTTPException(status_code=500, detail="Failed to create product")
        
        return result
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/products", response_model=List[ProductResponse])
def list_products(
    search: Optional[str] = Query(None),
    category: Optional[str] = Query(None),
    in_stock: Optional[bool] = Query(None),
    page: int = Query(1, ge=1),
    limit: int = Query(100, ge=1, le=200),
    current_user = Depends(get_current_user)
):
    """
    List all products with stock status
    """
    products = get_all_products(search, category, in_stock, page, limit)
    return products

@router.get("/products/{product_id}", response_model=ProductResponse)
def get_product(
    product_id: str,
    current_user = Depends(get_current_user)
):
    """
    Get product details with stock status
    """
    product = get_product_by_id(product_id)
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    return product

@router.put("/products/{product_id}", response_model=ProductResponse)
def update_product_endpoint(
    product_id: str,
    product: ProductUpdate,
    current_user = Depends(require_super_admin)
):
    """
    Update product (Super Admin only)
    """
    try:
        result = update_product(product_id, product)
        if not result:
            raise HTTPException(status_code=404, detail="Product not found")
        return result
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.delete("/products/{product_id}")
def delete_product_endpoint(
    product_id: str,
    current_user = Depends(require_super_admin)
):
    """
    Delete product (Super Admin only)
    """
    try:
        result = delete_product(product_id, str(current_user['id']))
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/products/{product_id}/stock-check")
def check_product_stock(
    product_id: str,
    quantity: float = Query(..., gt=0),
    current_user = Depends(get_current_user)
):
    """
    Check if product has sufficient stock
    """
    result = check_stock_availability(product_id, quantity)
    return result

# ============================================
# ORDER ENDPOINTS
# ============================================

@router.post("/orders", response_model=OrderResponse)
def create_order_endpoint(
    order: OrderCreate,
    current_user = Depends(require_role(['salesman', 'super_admin']))
):
    """
    Create new order (Salesman/Admin)
    Auto-calculates total from product prices
    """
    try:
        result = create_order(order, str(current_user['id']))
        if not result:
            raise HTTPException(status_code=500, detail="Failed to create order")
        return result
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/orders", response_model=List[OrderListItem])
def list_orders(
    search: Optional[str] = Query(None),
    customer_id: Optional[str] = Query(None),
    customer_type: Optional[str] = Query(None),
    order_status: Optional[str] = Query(None),
    payment_status: Optional[str] = Query(None),
    start_date: Optional[str] = Query(None),
    end_date: Optional[str] = Query(None),
    page: int = Query(1, ge=1),
    limit: int = Query(50, ge=1, le=100),
    current_user = Depends(get_current_user)
):
    """
    List orders (role-based filtering)
    - Salesman: only their own orders
    - Admin: all orders
    
    Filters:
    - search: Search orders by customer name (partial, case-insensitive)
    - customer_id: Filter by customer UUID
    - order_status: Filter by order status (draft, pending, approved, dispatched, delivered, cancelled)
    - payment_status: Filter by payment status (paid, partial, unpaid)
    - start_date: Filter orders from this date (YYYY-MM-DD)
    - end_date: Filter orders up to this date (YYYY-MM-DD)
    """
    # Role-based filtering
    salesman_id = None
    if current_user['role'] == 'salesman':
        salesman_id = str(current_user['id'])
    
    # If dealer, only see their own orders (matched against customer_id in orders table)
    if current_user['role'] == 'dealer':
        customer_id = str(current_user.get('dealer_id'))
    
    orders = get_orders(
        salesman_id=salesman_id,
        customer_id=customer_id,
        status=order_status,
        payment_status=payment_status,
        date_from=start_date,
        date_to=end_date,
        search=search,
        customer_type=customer_type,
        page=page,
        limit=limit
    )
    return orders


@router.get("/orders/my-orders", response_model=List[OrderListItem])
def get_my_orders(
    page: int = Query(1, ge=1),
    limit: int = Query(50, ge=1, le=100),
    current_user = Depends(require_role(['salesman', 'super_admin']))
):
    """ 
    Get logged-in salesman's orders
    """
    orders = get_salesman_orders(str(current_user['id']), page, limit)
    return orders

@router.get("/orders/{order_id}", response_model=OrderResponse)
def get_order(
    order_id: str,
    current_user = Depends(get_current_user)
):
    """
    Get order details with items
    """
    order = get_order_by_id(order_id)
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    
    # Permission check:
    # - Salesman: only their own orders
    # - Dealer: only their own orders (as customer)
    # - Admin: all orders
    is_admin = current_user['role'] in ['super_admin', 'office_admin']
    is_owner_salesman = current_user['role'] == 'salesman' and str(order['salesman_id']) == str(current_user['id'])
    is_owner_dealer = current_user['role'] == 'dealer' and str(order['customer_id']) == str(current_user.get('dealer_id'))
    
    if not (is_admin or is_owner_salesman or is_owner_dealer):
        raise HTTPException(status_code=403, detail="Access denied")
    
    return order


@router.patch("/orders/{order_id}", response_model=OrderResponse)
def update_order_endpoint(
    order_id: str,
    order_data: OrderUpdate,
    current_user = Depends(get_current_user)
):
    """
    Update order details (draft orders only)
    """
    try:
        order = get_order_by_id(order_id)
        if not order:
            raise HTTPException(status_code=404, detail="Order not found")
        
        # Permission check: salesman can only edit their own orders
        # Admins can edit any order
        is_owner = str(order['salesman']['id']) == str(current_user['id'])
        is_admin = current_user['role'] in ['super_admin', 'office_admin']
        
        if not (is_owner or is_admin):
            raise HTTPException(status_code=403, detail="Access denied")
            
        result = update_order(order_id, order_data)
        return result
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/orders/{order_id}/items", response_model=List[dict])
def get_order_items_endpoint(
    order_id: str,
    current_user = Depends(get_current_user)
):
    """
    Get items for a specific order
    """
    order = get_order_by_id(order_id)
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    
    # Salesman can only view items of their own orders
    if current_user['role'] == 'salesman' and str(order['salesman_id']) != str(current_user['id']):
        raise HTTPException(status_code=403, detail="Access denied")
        
    # We can use the helper directly since we already validated access
    # But wait, get_order_by_id ALREADY returns items. 
    # The user asked for an API where they provide order id and it fetches items.
    # So we can just return order['items']
    return order['items']

@router.put("/orders/{order_id}/submit")
def submit_order(
    order_id: str,
    current_user = Depends(require_role(['salesman', 'super_admin']))
):
    """
    Submit order (draft → submitted)
    """
    try:
        order = get_order_by_id(order_id)
        if not order:
            raise HTTPException(status_code=404, detail="Order not found")
        
        # Salesman can only submit their own orders
        if current_user['role'] == 'salesman' and str(order['salesman_id']) != str(current_user['id']):
            raise HTTPException(status_code=403, detail="Access denied")
        
        result = update_order_status(order_id, 'submitted')
        return result
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

@router.put("/orders/{order_id}/approve")
def approve_order(
    order_id: str,
    current_user = Depends(require_role(['super_admin', 'office_admin']))
):
    """
    Approve order (submitted → approved) - Admin only
    """
    try:
        result = update_order_status(order_id, 'approved', str(current_user['id']))
        return result
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

@router.put("/orders/{order_id}/dispatch")
def dispatch_order(
    order_id: str,
    current_user = Depends(require_role(['super_admin', 'office_admin']))
):
    """
    Mark order as dispatched (approved → dispatched) - Admin only
    """
    try:
        result = update_order_status(order_id, 'dispatched')
        return result
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

@router.put("/orders/{order_id}/deliver")
def deliver_order(
    order_id: str,
    current_user = Depends(require_role(['super_admin', 'office_admin']))
):
    """
    Mark order as delivered (dispatched → delivered) - Admin only
    """
    try:
        result = update_order_status(order_id, 'delivered')
        return result
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

@router.put("/orders/{order_id}/cancel")
def cancel_order(
    order_id: str,
    current_user = Depends(require_role(['super_admin', 'office_admin']))
):
    """
    Cancel order - Admin only
    """
    try:
        result = update_order_status(order_id, 'cancelled')
        return result
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

@router.delete("/orders/{order_id}")
@router.post("/orders/{order_id}/delete")
@router.put("/orders/{order_id}/delete")
def delete_order_endpoint(
    order_id: str,
    current_user = Depends(get_current_user)
):
    """
    Soft delete order (Admin or Salesman who created it)
    Only draft orders can be deleted.
    """
    try:
        order = get_order_by_id(order_id)
        if not order:
            raise HTTPException(status_code=404, detail="Order not found")
            
        # Permission check: salesman can only delete their own orders
        # Admins can delete any draft order
        is_owner = str(order['salesman']['id']) == str(current_user['id'])
        is_admin = current_user['role'] in ['super_admin', 'office_admin']
        
        if not (is_owner or is_admin):
            raise HTTPException(status_code=403, detail="Access denied")
            
        delete_order(order_id, str(current_user['id']))
        return {"message": "Order deleted successfully"}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
