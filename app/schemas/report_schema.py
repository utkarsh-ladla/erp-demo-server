from typing import List

from pydantic import BaseModel


class ProfitLossBreakdownItem(BaseModel):
    label: str
    amount: float


class ProfitLossSummaryResponse(BaseModel):
    totalSales: float
    totalExpenses: float
    directCosts: float
    grossProfit: float
    netProfit: float
    incomeBreakdown: List[ProfitLossBreakdownItem]
    expenseBreakdown: List[ProfitLossBreakdownItem]


class TrendItem(BaseModel):
    date: str
    amount: float


class TopCustomer(BaseModel):
    name: str
    amount: float


class SalesReportResponse(BaseModel):
    totalOrders: int
    totalSales: float
    growth: str
    salesTrend: List[TrendItem]
    topCustomers: List[TopCustomer]


class ExpenseReportResponse(BaseModel):
    totalExpenses: float
    directCosts: float
    expenseBreakdown: List[ProfitLossBreakdownItem]
    expenseTrend: List[TrendItem]
