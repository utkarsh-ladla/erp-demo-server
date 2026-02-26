import uuid
from fastapi import APIRouter, Depends, HTTPException, Query
from typing import List, Dict, Any, Optional
from datetime import date
from app.middlewares.auth_middleware import get_current_user
from app.schemas.stock_schema import (
    LocationCreate, LocationResponse,
    TransactionCreate, TransferCreate,
    StockSummaryResponse, AlertResponse,
    LocationInventoryResponse
)
from app.crud.stock_crud import (
    create_location, get_all_locations,
    get_stock_summary, get_low_stock_alerts,
    create_transaction, create_transfer, get_stock_ledger,
    get_location_inventory
)
from app.crud.product_crud import get_product_by_code

router = APIRouter(prefix="/stock", tags=["Stock Management"])

# Locations
@router.post("/locations", response_model=LocationResponse, status_code=201)
def create_location_endpoint(
    location: LocationCreate,
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    try:
        result = create_location(location)
        if not result:
            raise HTTPException(status_code=500, detail="Failed to create location")
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/locations", response_model=List[Dict[str, Any]])
def get_locations_endpoint(
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    try:
        results = get_all_locations()
        # Ensure ID is string for frontend consistency? 
        # Pydantic schema expects UUID, database returns UUID. Should be fine.
        return results
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/locations/{location_id}/inventory", response_model=List[LocationInventoryResponse])
def get_location_inventory_endpoint(
    location_id: str,
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    try:
        return get_location_inventory(location_id)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

# Summary & Alerts
@router.get("/summary", response_model=List[StockSummaryResponse])
def get_stock_summary_endpoint(
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    try:
        # returns product_id, product_name, quantity (global), price, min_stock_level
        return get_stock_summary()
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/alerts", response_model=List[AlertResponse])
def get_alerts_endpoint(
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    try:
        return get_low_stock_alerts()
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

# Transactions
@router.post("/transaction", status_code=201)
def create_transaction_endpoint(
    txn: TransactionCreate,
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    try:
        # 1. Resolve Product ID (Handle Code vs UUID)
        if isinstance(txn.product_id, str):
            try:
                # Try to parse as UUID to see if it's already a valid UUID string
                uuid_obj = uuid.UUID(txn.product_id)
                txn.product_id = uuid_obj
            except ValueError:
                # It's not a UUID, try to find by code
                product = get_product_by_code(txn.product_id)
                if not product:
                    raise HTTPException(status_code=404, detail=f"Product with code '{txn.product_id}' not found")
                txn.product_id = product['id']

        # 2. Resolve Location for Inward
        if txn.type == 'inward':
             # If destination is provided but source is not, map dest -> source (as source_location_id in crud means 'target')
             if not txn.source_location_id and txn.destination_location_id:
                 txn.source_location_id = txn.destination_location_id
             
             if not txn.source_location_id:
                 raise HTTPException(status_code=422, detail="Destination location is required for Inward transaction")

        elif txn.type == 'outward':
             if not txn.source_location_id:
                  raise HTTPException(status_code=422, detail="Source location is required for Outward transaction")

        result = create_transaction(txn, str(current_user['id']))
        if not result:
            raise HTTPException(status_code=500, detail="Failed to record transaction")
        return result
    except HTTPException as he:
        raise he
    except Exception as e:
        print(f"Error recording transaction: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/transfer", status_code=201)
def create_transfer_endpoint(
    txn: TransferCreate,
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    try:
        result = create_transfer(txn, str(current_user['id']))
        if not result:
            raise HTTPException(status_code=500, detail="Failed to transfer stock")
        return result
    except Exception as e:
        print(f"Error transferring stock: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/ledger")
def get_stock_ledger_endpoint(
    filters: Dict[str, Any] = {},
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """
    Fetch stock ledger with filters.
    Request Body: { startDate: 'YYYY-MM-DD', endDate: 'YYYY-MM-DD', productId: 'uuid' }
    """
    try:
        date_from = filters.get('startDate')
        date_to = filters.get('endDate')
        product_id = filters.get('productId')
        
        # Resolve Product ID if it's a code
        if product_id and isinstance(product_id, str):
            try:
                # Try to parse as UUID
                uuid.UUID(product_id)
            except ValueError:
                # It's not a UUID, try to find by code
                product = get_product_by_code(product_id)
                if not product:
                    # If not found, we can return empty list or raise 404. 
                    # For filtering, empty list might be safer if user is just typing.
                    # But 404 is more explicit. Let's return results = [] if code is invalid.
                    return []
                product_id = product['id']

        results = get_stock_ledger(date_from, date_to, product_id)
        return results
    except Exception as e:
        print(f"Error fetching ledger: {e}")
        raise HTTPException(status_code=500, detail=str(e))
