from datetime import date

from fastapi import APIRouter, Depends, Query, Response

from app.crud.office_crud import format_csv
from app.crud.report_crud import profit_loss_summary, sales_report, expense_report
from app.middlewares.auth_middleware import require_role
from app.schemas.report_schema import ProfitLossSummaryResponse, SalesReportResponse, ExpenseReportResponse

router = APIRouter(prefix="/reports", tags=["Reports"])
reports_guard = require_role(["super_admin", "accounts_manager"])


@router.get("/profit-loss", response_model=ProfitLossSummaryResponse)
def get_profit_loss(
    fromDate: str | None = Query(None),
    toDate: str | None = Query(None),
    groupBy: str = Query("monthly", pattern="^(daily|monthly|yearly)$"),
    current_user=Depends(reports_guard),
):
    f_date = fromDate if fromDate and fromDate.strip() else None
    t_date = toDate if toDate and toDate.strip() else None
    return profit_loss_summary(f_date, t_date, groupBy)


@router.get("/sales", response_model=SalesReportResponse)
def get_sales_report(
    fromDate: str | None = Query(None),
    toDate: str | None = Query(None),
    groupBy: str = Query("daily", pattern="^(daily|monthly|yearly)$"),
    current_user=Depends(reports_guard),
):
    f_date = fromDate if fromDate and fromDate.strip() else None
    t_date = toDate if toDate and toDate.strip() else None
    return sales_report(f_date, t_date, groupBy)


@router.get("/expenses", response_model=ExpenseReportResponse)
def get_expense_report(
    fromDate: str | None = Query(None),
    toDate: str | None = Query(None),
    groupBy: str = Query("monthly", pattern="^(daily|monthly|yearly)$"),
    current_user=Depends(reports_guard),
):
    f_date = fromDate if fromDate and fromDate.strip() else None
    t_date = toDate if toDate and toDate.strip() else None
    return expense_report(f_date, t_date, groupBy)


@router.get("/profit-loss/export")
def export_profit_loss(
    fromDate: str | None = Query(None),
    toDate: str | None = Query(None),
    format: str = Query("pdf", pattern="^(pdf|xlsx)$"),
    current_user=Depends(reports_guard),
):
    f_date = fromDate if fromDate and fromDate.strip() else None
    t_date = toDate if toDate and toDate.strip() else None
    data = profit_loss_summary(f_date, t_date, "monthly")
    csv_bytes = format_csv([
        {"metric": "totalSales", "value": data["totalSales"]},
        {"metric": "totalExpenses", "value": data["totalExpenses"]},
        {"metric": "directCosts", "value": data["directCosts"]},
        {"metric": "grossProfit", "value": data["grossProfit"]},
        {"metric": "netProfit", "value": data["netProfit"]},
    ])
    media = "application/pdf" if format == "pdf" else "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    return Response(content=csv_bytes, media_type=media, headers={"Content-Disposition": f"attachment; filename=profit_loss.{format}"})
