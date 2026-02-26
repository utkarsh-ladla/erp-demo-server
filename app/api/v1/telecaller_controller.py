from fastapi import APIRouter, Depends, HTTPException, status
from typing import List, Dict, Any, Optional
from uuid import UUID
from app.middlewares.auth_middleware import get_current_user
from app.schemas.telecaller_schema import (
    TelecallerLead, CallCreate, CallResponse, 
    FollowupResponse, TelecallerActivity, TelecallerOrderCreate, LeadType, FollowupCreate
)
from app.schemas.sales_schema import CustomerCreate
from app.schemas.dealer_schema import DealerOrderCreate
from app.crud import telecaller_crud, order_crud, dealer_crud, customer_crud
from app.core.database import execute_query

router = APIRouter(prefix="/telecaller", tags=["Telecaller Module"])

def telecaller_guard(current_user: Dict[str, Any] = Depends(get_current_user)):
    """Guard to ensure user has telecaller or super_admin role"""
    if current_user.get("role") not in ["telecaller", "super_admin"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied: Restricted to Telecallers or Admins"
        )
    return current_user

@router.post("/leads", response_model=Dict[str, Any], status_code=status.HTTP_201_CREATED)
def onboard_lead(
    payload: CustomerCreate,
    current_user: Dict[str, Any] = Depends(telecaller_guard)
):
    """
    Onboard a new lead (Customer or Dealer).
    - If lead_type = 'customer': Creates a Customer.
    - If lead_type = 'dealer': Creates a Dealer lead (is_active=False).
    """
    try:
        # Assign current telecaller if not provided
        if not payload.telecaller_id:
            payload.telecaller_id = UUID(current_user['id'])
            
        if payload.lead_type == 'dealer':
            # Create Dealer using telecaller-specific CRUD
            result = telecaller_crud.create_telecaller_dealer_lead(payload)
            if not result:
                raise HTTPException(status_code=500, detail="Failed to create dealer lead")
            
            # Create allocation
            if payload.telecaller_id:
                telecaller_crud.allocate_lead(
                    telecaller_id=payload.telecaller_id,
                    lead_id=UUID(str(result['dealer']['id'])),
                    lead_type='dealer'
                )
            
            return {
                "message": "Dealer lead onboarded successfully",
                "data": result
            }
        else:
            # Create Customer using telecaller-specific CRUD
            result = telecaller_crud.create_telecaller_customer_lead(payload)
            if not result:
                raise HTTPException(status_code=500, detail="Failed to create customer lead")
                
            # Create allocation
            if payload.telecaller_id:
                telecaller_crud.allocate_lead(
                    telecaller_id=payload.telecaller_id,
                    lead_id=UUID(str(result['id'])),
                    lead_type='customer'
                )
                
            return {
                "message": "Customer lead onboarded successfully",
                "data": result
            }

    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@router.get("/leads", response_model=List[TelecallerLead])
def get_leads(
    search: Optional[str] = None,
    status: Optional[str] = None,
    current_user: Dict[str, Any] = Depends(telecaller_guard)
):
    """Get leads assigned to the current telecaller with optional filtering"""
    if current_user.get("role") == "super_admin":
        return telecaller_crud.get_assigned_leads(None, search, status)
    return telecaller_crud.get_assigned_leads(current_user["id"], search, status)

@router.post("/orders", status_code=status.HTTP_201_CREATED)
def create_telecaller_order(
    payload: TelecallerOrderCreate,
    current_user: Dict[str, Any] = Depends(telecaller_guard)
):
    """
    Create an order for a Telecaller lead (Dealers only).
    """
    try:
        if payload.lead_type != LeadType.DEALER:
            raise HTTPException(
                status_code=400, 
                detail="Only dealer orders can be created via this endpoint"
            )

        # Fetch Dealer Code
        dealer_query = "SELECT dealer_code FROM dealers WHERE id = %s"
        dealer_res = execute_query(dealer_query, (str(payload.lead_id),))
        if not dealer_res or not dealer_res[0]['dealer_code']:
            raise HTTPException(status_code=400, detail="Selected dealer does not have a valid dealer code")
        
        dealer_code = dealer_res[0]['dealer_code']
        created_orders = []
        
        # Create order for each product
        for product in payload.products:
            dealer_order_data = DealerOrderCreate(
                productId=product.product_id,
                quantity=product.quantity
            )
            # Dealer orders are separate
            res = dealer_crud.create_dealer_order(dealer_code, dealer_order_data)
            if res:
                created_orders.append(res)
        
        return {
            "message": f"Successfully created {len(created_orders)} dealer orders",
            "orders": created_orders
        }

    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        if isinstance(e, HTTPException):
            raise e
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/calls", status_code=status.HTTP_201_CREATED)
def record_call(
    payload: CallCreate, 
    current_user: Dict[str, Any] = Depends(telecaller_guard)
):
    """Log a call result and create a follow-up if specified"""
    try:
        return telecaller_crud.log_call(current_user["id"], payload)
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@router.get("/followups", response_model=List[FollowupResponse])
def get_followups(current_user: Dict[str, Any] = Depends(telecaller_guard)):
    """Get pending follow-ups. Admins see all."""
    if current_user.get("role") in ["super_admin", "office_admin"]:
        return telecaller_crud.get_pending_followups(None)
    return telecaller_crud.get_pending_followups(current_user["id"])

@router.post("/followups", response_model=FollowupResponse)
def create_followup_api(
    payload: FollowupCreate,
    current_user: Dict[str, Any] = Depends(telecaller_guard)
):
    """
    Create a new follow-up for the current telecaller
    """

    # Optional validation
    if payload.lead_type not in ["dealer", "customer"]:
        raise HTTPException(status_code=400, detail="Invalid lead_type")

    return telecaller_crud.create_followup(
        telecaller_id=current_user["id"],
        data=payload.dict()
    )


@router.get("/history", response_model=List[CallResponse])
def get_history(
    lead_id: Optional[UUID] = None, 
    current_user: Dict[str, Any] = Depends(telecaller_guard)
):
    """Get call interaction history"""
    return telecaller_crud.get_call_history(current_user["id"], lead_id)

@router.get("/activity", response_model=TelecallerActivity)
def get_activity_stats(current_user: Dict[str, Any] = Depends(telecaller_guard)):
    """Get daily activity statistics for the telecaller dashboard"""
    # Need to enrich stats with 'Orders Generated'
    stats = telecaller_crud.get_daily_activity_stats(current_user["id"])
    
    # Calculate orders generated today in IST
    import pytz
    from datetime import datetime
    ist = pytz.timezone('Asia/Kolkata')
    today = datetime.now(ist).date()
    
    # Calculate orders generated today
    # 1. Customer Orders (Telecaller is salesman_id)
    cust_orders_query = """
        SELECT COUNT(*) as count FROM orders 
        WHERE salesman_id = %s 
        AND (created_at AT TIME ZONE 'UTC' AT TIME ZONE 'Asia/Kolkata')::date = %s
    """
    cust_orders = execute_query(cust_orders_query, (str(current_user['id']), today))
    cust_count = cust_orders[0]['count'] if cust_orders else 0
    
    # 2. Dealer Orders (Link via dealer_code to assigned telecaller)
    dealer_orders_query = """
        SELECT COUNT(*) as count 
        FROM dealer_orders deo
        JOIN dealers d ON deo.dealer_code = d.dealer_code
        WHERE d.telecaller_id = %s 
        AND (deo.created_at AT TIME ZONE 'UTC' AT TIME ZONE 'Asia/Kolkata')::date = %s
    """
    dealer_orders = execute_query(dealer_orders_query, (str(current_user['id']), today))
    dealer_count = dealer_orders[0]['count'] if dealer_orders else 0
    
    stats['orders_generated'] = cust_count + dealer_count
    
    # Calculate conversion rate
    if stats['total_calls'] > 0:
        stats['conversion_rate'] = round((stats['interested_count'] / stats['total_calls']) * 100, 2)
    else:
        stats['conversion_rate'] = 0.0
        
    return stats

@router.patch("/followups/{followup_id}/complete", status_code=status.HTTP_200_OK)
def complete_followup(
    followup_id: UUID,
    current_user: Dict[str, Any] = Depends(telecaller_guard)
):
    """Mark a specific follow-up as completed"""
    return telecaller_crud.mark_followup_complete(current_user["id"], followup_id)


@router.post("/reallocate", status_code=status.HTTP_200_OK)
def reallocate_lead(
    payload: Dict[str, Any],
    current_user: Dict[str, Any] = Depends(telecaller_guard)
):
    """
    Re-assign a lead to a different telecaller.
    Payload: { "lead_id": str, "lead_type": str, "new_telecaller_id": str }
    """
    # Ensure only admins can reallocate? 
    # The requirement says "admin can assign delaer to tellercaller directly from herer"
    # telecaller_guard allows 'telecaller' and 'super_admin'.
    # We should strictly enforce Admin for this action if that's the requirement, 
    # but the UI will hide the button. Let's add a check for safety.
    if current_user.get("role") not in ["super_admin", "office_admin"]:
         raise HTTPException(status_code=403, detail="Only Admins can reallocate leads")

    try:
        lead_id = UUID(payload.get("lead_id"))
        lead_type = payload.get("lead_type")
        new_telecaller_id = UUID(payload.get("new_telecaller_id"))

        if not all([lead_id, lead_type, new_telecaller_id]):
             raise HTTPException(status_code=400, detail="Missing required fields")

        success = telecaller_crud.reallocate_lead(lead_id, lead_type, new_telecaller_id)
        if not success:
            raise HTTPException(status_code=500, detail="Failed to reallocate lead")
            
        return {"message": "Lead reallocated successfully"}

    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid UUID format")
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
