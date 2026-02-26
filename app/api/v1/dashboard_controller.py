from fastapi import APIRouter, Depends, HTTPException, status
from typing import List, Dict, Any
from uuid import UUID
from app.schemas.dashboard_schema import WidgetCreate, WidgetUpdate, WidgetResponse
from app.crud import dashboard_crud
from app.middlewares.auth_middleware import get_current_user

router = APIRouter(
    prefix="/dashboard",
    tags=["Dashboard"]
)

@router.post("/widgets", response_model=WidgetResponse, status_code=status.HTTP_201_CREATED)
def create_widget_endpoint(
    widget: WidgetCreate,
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """
    Create a new dashboard widget.
    """
    result = dashboard_crud.create_widget(widget, str(current_user['id']))
    if not result:
        raise HTTPException(status_code=500, detail="Failed to create widget")
    return result

@router.get("/widgets", response_model=List[WidgetResponse])
def list_widgets(
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """
    List all dashboard widgets.
    """
    return dashboard_crud.get_all_widgets()

@router.get("/widgets/{widget_id}", response_model=WidgetResponse)
def get_widget(
    widget_id: UUID,
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """
    Get a specific widget by ID.
    """
    widget = dashboard_crud.get_widget_by_id(str(widget_id))
    if not widget:
        raise HTTPException(status_code=404, detail="Widget not found")
    return widget

@router.patch("/widgets/{widget_id}", response_model=WidgetResponse)
def update_widget_endpoint(
    widget_id: UUID,
    widget: WidgetUpdate,
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """
    Update a widget.
    """
    result = dashboard_crud.update_widget(str(widget_id), widget)
    if not result:
        raise HTTPException(status_code=404, detail="Widget not found")
    return result

@router.delete("/widgets/{widget_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_widget_endpoint(
    widget_id: UUID,
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """
    Delete a widget (soft delete).
    """
    success = dashboard_crud.delete_widget(str(widget_id), str(current_user['id']))
    if not success:
        raise HTTPException(status_code=404, detail="Widget not found or unauthorized")


# ============================================
# ANALYTICS ENDPOINTS - Real-time Data
# ============================================

@router.get("/overview")
def get_dashboard_overview(
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """
    Get overall dashboard metrics from all modules.
    Returns sales, production, stock, and transport metrics.
    """
    return dashboard_crud.get_dashboard_overview()

@router.get("/sales-analytics")
def get_sales_analytics(
    days: int = 30,
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """
    Get detailed sales analytics including trends and top customers.
    """
    return dashboard_crud.get_sales_analytics(days)

@router.get("/production-analytics")
def get_production_analytics(
    days: int = 30,
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """
    Get detailed production analytics including trends and status breakdown.
    """
    return dashboard_crud.get_production_analytics(days)

@router.get("/stock-analytics")
def get_stock_analytics(
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """
    Get detailed stock analytics including low stock alerts and category breakdown.
    """
    return dashboard_crud.get_stock_analytics()
