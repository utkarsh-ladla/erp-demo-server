from datetime import date
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query

from app.crud.dealer_crud import (
    admin_update_payment_status,
    create_dealer_order,
    create_payment_entry,
    create_scheme,
    delete_scheme,
    get_dealer_me,
    get_dealer_order,
    list_dealer_orders,
    list_dealer_products,
    list_payment_entries,
    list_schemes,
    outstanding_summary,
)
from app.middlewares.auth_middleware import require_role
from app.schemas.dealer_schema import (
    AdminPaymentStatusUpdate,
    DealerMeResponse,
    DealerOrderCreate,
    DealerOrderResponse,
    DealerPaymentEntryCreate,
    DealerPaymentEntryResponse,
    DealerProductResponse,
    DealerSchemeCreate,
    DealerSchemeResponse,
    OutstandingSummaryResponse,
    AdminDealerOrderCreate,
    AdminDealerOrderStatusUpdate,
)
from app.schemas.user_schema import DealerShortResponse

router = APIRouter(tags=["Dealer Portal"])
dealer_guard = require_role(["dealer", "super_admin", "office_admin"])


def _dealer_code(current_user: Dict[str, Any], dealer_code: Optional[str] = None) -> str:
    """
    Get dealer code. For super_admin/office_admin, allows passing a dealer_code or UUID via query param.
    For dealers, strictly uses their profile code.
    """
    role = current_user.get("role")
    is_admin = role in ["super_admin", "office_admin"]
    
    # Target code we want to resolve
    code_or_id = dealer_code if is_admin and dealer_code else current_user.get("dealer_code")
    
    if not code_or_id:
        raise HTTPException(status_code=403, detail="Please select the dealer first")

    # If it's a UUID, resolve it to the actual dealer_code
    try:
        from uuid import UUID
        UUID(str(code_or_id))
        is_uuid = True
    except (ValueError, TypeError):
        is_uuid = False

    if is_uuid:
        from app.crud.user_crud import get_user_with_role
        user = get_user_with_role(str(code_or_id))
        if user and user.get("dealer_code"):
            return user["dealer_code"]
        elif user:
            # If user found but has no code, use ID as fallback for now 
            # (but this is why history fails, so we prefer having human codes)
            return str(code_or_id)
        else:
            # Fallback to dealers table if not found in users (for leads without logins)
            from app.core.database import execute_query
            dealer = execute_query("SELECT dealer_code FROM dealers WHERE id = %s", (str(code_or_id),))
            if dealer and dealer[0].get("dealer_code"):
                return dealer[0]["dealer_code"]
                
            raise HTTPException(status_code=404, detail="Dealer not found")
            
    return code_or_id


@router.get("/dealer/me", response_model=DealerMeResponse)
def dealer_me(current_user: Dict[str, Any] = Depends(dealer_guard)):
    result = get_dealer_me(str(current_user["id"]))
    if not result:
        raise HTTPException(status_code=404, detail="User not found")
    return result


@router.get("/dealer/products", response_model=List[DealerProductResponse])
def dealer_products(current_user: Dict[str, Any] = Depends(dealer_guard)):
    return list_dealer_products()


@router.post("/dealer/orders", response_model=DealerOrderResponse, status_code=201)
def place_dealer_order(
    payload: DealerOrderCreate, 
    dealer_code: Optional[str] = Query(None),
    current_user: Dict[str, Any] = Depends(dealer_guard)
):
    try:
        result = create_dealer_order(_dealer_code(current_user, dealer_code), payload)
        if not result:
            raise HTTPException(status_code=400, detail="Unable to place order")
        return result
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/dealer/orders", response_model=List[DealerOrderResponse])
def dealer_orders(
    fromDate: Optional[str] = Query(None),
    toDate: Optional[str] = Query(None),
    status: Optional[str] = Query(None),
    dealer_code: Optional[str] = Query(None),
    page: int = Query(1, ge=1),
    limit: int = Query(10, ge=1, le=1000),
    current_user: Dict[str, Any] = Depends(dealer_guard),
):
    # Convert empty strings to None to avoid validation errors
    f_date = fromDate if fromDate and fromDate.strip() else None
    t_date = toDate if toDate and toDate.strip() else None
    return list_dealer_orders(_dealer_code(current_user, dealer_code), f_date, t_date, status, page, limit)


@router.get("/dealer/orders/{order_id}", response_model=DealerOrderResponse)
def dealer_order(
    order_id: str, 
    dealer_code: Optional[str] = Query(None),
    current_user: Dict[str, Any] = Depends(dealer_guard)
):
    result = get_dealer_order(order_id, _dealer_code(current_user, dealer_code))
    if not result:
        raise HTTPException(status_code=404, detail="Order not found")
    return result


@router.get("/dealer/outstanding-summary", response_model=OutstandingSummaryResponse)
def dealer_outstanding(
    dealer_code: Optional[str] = Query(None),
    current_user: Dict[str, Any] = Depends(dealer_guard)
):
    return outstanding_summary(_dealer_code(current_user, dealer_code))


@router.post("/dealer/payment-entries", response_model=DealerPaymentEntryResponse, status_code=201)
def dealer_payment_entry(
    payload: DealerPaymentEntryCreate, 
    dealer_code: Optional[str] = Query(None),
    current_user: Dict[str, Any] = Depends(dealer_guard)
):
    return create_payment_entry(_dealer_code(current_user, dealer_code), payload)


@router.get("/dealer/payment-entries", response_model=List[DealerPaymentEntryResponse])
def dealer_payment_entries(
    page: int = Query(1, ge=1),
    limit: int = Query(10, ge=1, le=100),
    dealer_code: Optional[str] = Query(None),
    current_user: Dict[str, Any] = Depends(dealer_guard)
):
    return list_payment_entries(_dealer_code(current_user, dealer_code), page, limit)


@router.patch("/admin/payment-entries/{record_id}/status", response_model=DealerPaymentEntryResponse)
def admin_payment_status(record_id: str, payload: AdminPaymentStatusUpdate, current_user: Dict[str, Any] = Depends(require_role(["super_admin", "office_admin"]))):
    result = admin_update_payment_status(record_id, payload.status.value)
    if not result:
        raise HTTPException(status_code=404, detail="Payment entry not found")
    return result


@router.get("/dealer/schemes", response_model=List[DealerSchemeResponse])
def dealer_schemes(active: bool = Query(True), current_user: Dict[str, Any] = Depends(dealer_guard)):
    return list_schemes(active)


@router.get("/dealer/schemes/{scheme_id}/progress")
def get_scheme_progress(
    scheme_id: str, 
    dealer_code: Optional[str] = Query(None),
    current_user: Dict[str, Any] = Depends(dealer_guard)
):
    from app.crud.dealer_crud import get_dealer_target_progress
    return get_dealer_target_progress(_dealer_code(current_user, dealer_code), scheme_id)


@router.post("/admin/schemes", response_model=DealerSchemeResponse, status_code=201)
def admin_create_scheme(payload: DealerSchemeCreate, current_user: Dict[str, Any] = Depends(require_role(["super_admin", "office_admin"]))):
    result = create_scheme(payload)
    if not result:
        raise HTTPException(status_code=400, detail="Unable to create scheme")
    return result


@router.delete("/admin/schemes/{scheme_id}", status_code=204)
def admin_delete_scheme(scheme_id: str, current_user: Dict[str, Any] = Depends(require_role(["super_admin", "office_admin"]))):
    delete_scheme(scheme_id)
    return None


# ============================================
# ADMIN DEALER MANAGEMENT
# ============================================

@router.get("/admin/dealers", response_model=List[DealerShortResponse])
def list_dealers_for_admin(
    search: Optional[str] = Query(None),
    current_user: Dict[str, Any] = Depends(require_role(["super_admin", "office_admin"]))
):
    """Fetch all dealers for selection in admin order creation."""
    from app.crud.dealer_crud import get_all_dealers
    return get_all_dealers(search)


@router.post("/admin/dealer-orders", response_model=DealerOrderResponse, status_code=201)
def place_admin_dealer_order(payload: AdminDealerOrderCreate, current_user: Dict[str, Any] = Depends(require_role(["super_admin", "office_admin"]))):
    """Allow admin to place an order on behalf of a dealer."""
    try:
        result = create_dealer_order(payload.dealer_code, payload)
        if not result:
            raise HTTPException(status_code=400, detail="Unable to place order. Verify product and dealer code.")
        return result
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.patch("/admin/dealer-orders/{order_id}/status", response_model=DealerOrderResponse)
def admin_update_order_status(
    order_id: str, 
    payload: AdminDealerOrderStatusUpdate, 
    current_user: Dict[str, Any] = Depends(require_role(["super_admin", "office_admin"]))
):
    """Allow admin to update order status (approve, dispatch, deliver)."""
    from app.crud.dealer_crud import update_dealer_order_status
    try:
        result = update_dealer_order_status(order_id, payload.status.value)
        if not result:
            raise HTTPException(status_code=404, detail="Order not found")
        return result
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
