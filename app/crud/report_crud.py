from datetime import date
from typing import Any, Dict, List, Optional

from app.core.database import execute_query
from app.crud.dealer_crud import dealer_income_total


def _group_expression(group_by: str) -> str:
    mapping = {
        "daily": "TO_CHAR(created_at::date, 'YYYY-MM-DD')",
        "monthly": "TO_CHAR(DATE_TRUNC('month', created_at), 'YYYY-MM')",
        "yearly": "TO_CHAR(DATE_TRUNC('year', created_at), 'YYYY')",
    }
    return mapping.get(group_by, mapping["monthly"])


def profit_loss_summary(from_date: Optional[str], to_date: Optional[str], group_by: str) -> Dict[str, Any]:
    # 1. Revenue: Dealer Orders + Direct Sales
    dealer_sales_q = "SELECT COALESCE(SUM(total_amount), 0)::float AS total FROM dealer_orders WHERE status IN ('Delivered', 'delivered')"
    direct_sales_q = "SELECT COALESCE(SUM(total), 0)::float AS total FROM sales WHERE status IN ('Delivered', 'delivered')"
    
    # 2. Expenses
    office_expense_q = "SELECT COALESCE(SUM(amount), 0)::float AS total FROM office_expenses WHERE 1=1"
    salary_q = "SELECT COALESCE(SUM(calculated_salary), 0)::float AS total FROM office_salary_records WHERE 1=1"
    transport_q = "SELECT COALESCE(SUM(amount), 0)::float AS total FROM trip_expenses WHERE 1=1"

    params: List[Any] = []
    if from_date:
        dealer_sales_q += " AND created_at::date >= %s"
        direct_sales_q += " AND created_at::date >= %s"
        office_expense_q += " AND expense_date >= %s"
        salary_q += " AND created_at::date >= %s"
        transport_q += " AND date >= %s"
        params.append(from_date)
    if to_date:
        dealer_sales_q += " AND created_at::date <= %s"
        direct_sales_q += " AND created_at::date <= %s"
        office_expense_q += " AND expense_date <= %s"
        salary_q += " AND created_at::date <= %s"
        transport_q += " AND date <= %s"
        params.append(to_date)

    # Execute Queries
    # We use the same params for all queries since looking at same date range
    # BUT execute_query expects a tuple/list per call.
    p_tuple = tuple(params)
    
    dealer_sales = execute_query(dealer_sales_q, p_tuple)[0]["total"]
    direct_sales = execute_query(direct_sales_q, p_tuple)[0]["total"]
    total_sales = dealer_sales + direct_sales

    office_expenses = execute_query(office_expense_q, p_tuple)[0]["total"]
    salary_expenses = execute_query(salary_q, p_tuple)[0]["total"]
    transport_expenses = execute_query(transport_q, p_tuple)[0]["total"]
    
    total_expenses = office_expenses + salary_expenses + transport_expenses
    
    # Simple P&L Logic
    gross_profit = total_sales # If we had COGS (Cost of Goods Sold), we'd subtract here. 
    # For now, let's assume Gross = Revenue (Service/Trading model without COGS tracking yet)
    # Or should we count Production costs? User didn't ask for it yet clearly.
    # Let's subtract 'direct costs' if any. 
    # Current code treated Transport as Direct Cost. Let's keep that pattern or simplify.
    # Actually, usually Transport is an expense. Sales - COGS = Gross. Gross - OpEx = Net.
    # Without COGS, Gross = Sales.
    
    net_profit = total_sales - total_expenses

    group_expr = _group_expression(group_by)
    
    # Income Breakdown (By Category)
    income_breakdown = [
        {"label": "Dealer Sales", "amount": dealer_sales},
        {"label": "Direct Sales", "amount": direct_sales}
    ]

    expense_breakdown = [
        {"label": "Office Expenses", "amount": office_expenses},
        {"label": "Salaries", "amount": salary_expenses},
        {"label": "Transport", "amount": transport_expenses},
    ]

    return {
        "totalSales": total_sales,
        "totalExpenses": total_expenses,
        "directCosts": 0, # Placeholder until we track BOM/Raw material costs
        "grossProfit": gross_profit,
        "netProfit": net_profit,
        "incomeBreakdown": income_breakdown,
        "expenseBreakdown": expense_breakdown,
    }


def sales_report(from_date: Optional[date], to_date: Optional[date], group_by: str) -> Dict[str, Any]:
    group_expr = _group_expression(group_by)
    params = []
    where_clause = " WHERE status IN ('Delivered', 'delivered')"
    
    if from_date:
        where_clause += " AND created_at::date >= %s"
        params.append(from_date)
    if to_date:
        where_clause += " AND created_at::date <= %s"
        params.append(to_date)

    # 1. Total Stats
    stats_q = f"""
        SELECT 
            COUNT(*) as total_orders,
            COALESCE(SUM(total_amount), 0)::float as total_sales
        FROM (
            SELECT total_amount, created_at, status FROM dealer_orders
            UNION ALL
            SELECT total::float as total_amount, created_at, status FROM sales
        ) combined {where_clause}
    """
    stats = execute_query(stats_q, tuple(params))[0]

    # 2. Trend
    trend_q = f"""
        SELECT 
            {group_expr} as date,
            SUM(total_amount)::float as amount
        FROM (
            SELECT total_amount, created_at, status FROM dealer_orders
            UNION ALL
            SELECT total::float as total_amount, created_at, status FROM sales
        ) combined
        {where_clause}
        GROUP BY date
        ORDER BY date ASC
    """
    trend = execute_query(trend_q, tuple(params))

    # Top Customers (Using Names from Users for Dealers and CustomerName for Direct Sales)
    top_customers_q = f"""
        SELECT 
            name,
            SUM(total_amount)::float as amount
        FROM (
            SELECT dlr_o.total_amount, dlr_o.status, dlr_o.created_at, u.name 
            FROM dealer_orders dlr_o
            JOIN users u ON dlr_o.dealer_code = u.dealer_code
            UNION ALL
            SELECT sls.total::float as total_amount, sls.status, sls.created_at, sls.customer_name as name
            FROM sales sls
        ) combined
        {where_clause}
        GROUP BY name
        ORDER BY amount DESC
        LIMIT 5
    """
    top_customers = execute_query(top_customers_q, tuple(params))

    return {
        "totalOrders": stats["total_orders"],
        "totalSales": stats["total_sales"],
        "growth": "0%", # Simplified for now
        "salesTrend": trend,
        "topCustomers": top_customers
    }


def expense_report(from_date: Optional[date], to_date: Optional[date], group_by: str) -> Dict[str, Any]:
    group_expr = _group_expression(group_by)
    params = []
    
    # Base queries for breakdown
    office_q = "SELECT COALESCE(SUM(amount), 0)::float as total FROM office_expenses WHERE 1=1"
    salary_q = "SELECT COALESCE(SUM(calculated_salary), 0)::float as total FROM office_salary_records WHERE 1=1"
    transport_q = "SELECT COALESCE(SUM(amount), 0)::float as total FROM trip_expenses WHERE 1=1"

    if from_date:
        office_q += " AND expense_date >= %s"
        salary_q += " AND created_at::date >= %s"
        transport_q += " AND date >= %s"
        params.append(from_date)
    if to_date:
        office_q += " AND expense_date <= %s"
        salary_q += " AND created_at::date <= %s"
        transport_q += " AND date <= %s"
        params.append(to_date)

    p_tuple = tuple(params)
    office_total = execute_query(office_q, p_tuple)[0]["total"]
    salary_total = execute_query(salary_q, p_tuple)[0]["total"]
    transport_total = execute_query(transport_q, p_tuple)[0]["total"]

    # Trend (Combined)
    trend_q = f"""
        SELECT 
            {group_expr} as date,
            SUM(amount)::float as amount
        FROM (
            SELECT amount, expense_date as created_at FROM office_expenses
            UNION ALL
            SELECT calculated_salary as amount, created_at FROM office_salary_records
            UNION ALL
            SELECT amount, date as created_at FROM trip_expenses
        ) combined
        WHERE 1=1
    """
    trend_params = []
    if from_date:
        trend_q += " AND created_at::date >= %s"
        trend_params.append(from_date)
    if to_date:
        trend_q += " AND created_at::date <= %s"
        trend_params.append(to_date)
    
    trend_q += " GROUP BY date ORDER BY date ASC"
    trend = execute_query(trend_q, tuple(trend_params))

    breakdown = [
        {"label": "Office", "amount": office_total},
        {"label": "Salaries", "amount": salary_total},
        {"label": "Transport", "amount": transport_total},
    ]

    return {
        "totalExpenses": office_total + salary_total + transport_total,
        "directCosts": transport_total,
        "expenseBreakdown": breakdown,
        "expenseTrend": trend
    }
