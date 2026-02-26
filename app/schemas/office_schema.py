import datetime as dt
from enum import Enum
from typing import List, Optional
from uuid import UUID

from pydantic import BaseModel, Field


class EmployeeStatus(str, Enum):
    active = "active"
    inactive = "inactive"


class AttendanceStatus(str, Enum):
    present = "Present"
    absent = "Absent"
    half_day = "Half Day"
    leave = "Leave"
    holiday = "Holiday"


class LeaveApprovalStatus(str, Enum):
    pending = "Pending"
    approved = "Approved"
    rejected = "Rejected"


class EmployeeBase(BaseModel):
    employeeName: str = Field(..., min_length=2, max_length=255)
    employeeId: str = Field(..., min_length=2, max_length=50)
    department: Optional[str] = Field(None, max_length=100)
    role: str = Field(..., min_length=2, max_length=100)
    mobileNumber: Optional[str] = Field(None, max_length=20)
    email: Optional[str] = Field(None, max_length=255)
    joiningDate: dt.date
    salary: float = Field(0, ge=0)
    status: EmployeeStatus = EmployeeStatus.active
    photoPath: Optional[str] = None
    idCardPath: Optional[str] = None


class EmployeeCreate(EmployeeBase):
    createPortalLogin: bool = False
    password: Optional[str] = None


class EmployeeUpdate(BaseModel):
    employeeName: Optional[str] = Field(None, min_length=2, max_length=255)
    department: Optional[str] = Field(None, min_length=2, max_length=100)
    role: Optional[str] = Field(None, min_length=2, max_length=100)
    mobileNumber: Optional[str] = Field(None, max_length=20)
    email: Optional[str] = Field(None, max_length=255)
    joiningDate: Optional[dt.date] = None
    salary: Optional[float] = Field(None, ge=0)
    status: Optional[EmployeeStatus] = None
    photoPath: Optional[str] = None
    idCardPath: Optional[str] = None
    createPortalLogin: Optional[bool] = False
    password: Optional[str] = None


class EmployeeResponse(EmployeeBase):
    id: UUID
    created_at: dt.datetime
    updated_at: dt.datetime


class AttendanceCreate(BaseModel):
    employeeId: str
    date: dt.date
    status: AttendanceStatus
    department: Optional[str] = None
    checkIn: Optional[dt.datetime] = None
    checkOut: Optional[dt.datetime] = None
    isHalfDay: bool = False


class AttendanceUpdate(BaseModel):
    attendanceDate: Optional[dt.date] = Field(None, alias="date")
    status: Optional[AttendanceStatus] = None
    department: Optional[str] = None
    checkIn: Optional[dt.datetime] = None
    checkOut: Optional[dt.datetime] = None
    isHalfDay: Optional[bool] = None


class AttendanceResponse(BaseModel):
    id: UUID
    employeeId: str
    employeeName: Optional[str] = None
    date: dt.date
    status: AttendanceStatus
    department: str
    checkIn: Optional[dt.datetime] = None
    checkOut: Optional[dt.datetime] = None
    isHalfDay: bool = False
    created_at: dt.datetime
    updated_at: dt.datetime


class LeaveCreate(BaseModel):
    employeeId: str
    leaveType: str
    fromDate: dt.date
    toDate: dt.date
    reason: Optional[str] = None


class LeaveStatusUpdate(BaseModel):
    approvalStatus: LeaveApprovalStatus


class LeaveResponse(BaseModel):
    id: UUID
    employeeId: str
    employeeName: Optional[str] = None
    leaveType: str
    fromDate: dt.date
    toDate: dt.date
    reason: Optional[str] = None
    approvalStatus: LeaveApprovalStatus
    created_at: dt.datetime
    updated_at: dt.datetime


class SalaryCalculationRequest(BaseModel):
    employeeId: str
    month: str = Field(..., pattern=r"^\d{4}-\d{2}$")
    fixedSalary: Optional[float] = Field(None, ge=0)
    deductions: float = Field(0, ge=0)


class SalaryRecordCreate(BaseModel):
    employeeId: str
    month: str = Field(..., pattern=r"^\d{4}-\d{2}$")
    fixedSalary: float = Field(..., ge=0)
    deductions: float = Field(0, ge=0)
    presentDays: float = Field(..., ge=0)
    halfDays: int = Field(0, ge=0)
    leavesTaken: float = Field(0, ge=0)
    workingDays: int = Field(..., ge=1)
    calculatedSalary: float = Field(..., ge=0)
    absentDays: int = 0
    status: str = "Generated"


class SalaryRecordResponse(BaseModel):
    id: UUID
    employeeId: str
    employeeName: Optional[str] = None
    month: str
    fixedSalary: float
    deductions: float
    presentDays: float
    halfDays: int
    leavesTaken: float
    workingDays: int
    calculatedSalary: float
    absentDays: int = 0
    status: str
    created_at: dt.datetime


class ExpenseCreate(BaseModel):
    expenseType: str
    amount: float = Field(..., gt=0)
    date: dt.date
    remarks: Optional[str] = None


class ExpenseUpdate(BaseModel):
    expenseType: Optional[str] = None
    amount: Optional[float] = Field(None, gt=0)
    expenseDate: Optional[dt.date] = Field(None, alias="date")
    remarks: Optional[str] = None


class ExpenseResponse(BaseModel):
    id: UUID
    expenseType: str
    amount: float
    date: dt.date
    remarks: Optional[str] = None
    created_at: dt.datetime
    updated_at: dt.datetime


class DocumentResponse(BaseModel):
    id: UUID
    employeeId: str
    uploadType: str
    fileName: str
    fileType: Optional[str]
    fileSize: int
    downloadUrl: str
    fileUrl: Optional[str] = None
    created_at: dt.datetime


class DealerTrackingCreate(BaseModel):
    dealerName: str
    area: Optional[str] = None
    mobile: Optional[str] = None
    openingOrder: Optional[str] = None
    currentStock: Optional[str] = None
    paymentStatus: Optional[str] = None
    retailerCoverage: Optional[str] = None
    feedback: Optional[str] = None
    nextVisitDate: Optional[dt.date] = None
    representativeName: Optional[str] = None


class DealerTrackingResponse(DealerTrackingCreate):
    id: UUID
    created_at: dt.datetime


class MonthlyTargetCreate(BaseModel):
    monthYear: str = Field(..., pattern=r"^\d{4}-\d{2}$")
    totalDealersActive: Optional[int] = 0
    totalQuintalSales: Optional[float] = 0
    totalRetailerConnected: Optional[int] = 0
    collectionStatus: Optional[str] = None
    targetAchieved: Optional[str] = "No"


class MonthlyTargetResponse(MonthlyTargetCreate):
    id: UUID
    created_at: dt.datetime


class DailySalesItem(BaseModel):
    dealerName: str
    orderQty: Optional[str] = None
    retailerCovered: Optional[str] = None
    payment: Optional[str] = None
    remark: Optional[str] = None


class DailySalesReportCreate(BaseModel):
    reportDate: dt.date
    totalSales: Optional[float] = 0
    representativeName: Optional[str] = None
    items: List[DailySalesItem]


class DailySalesReportResponse(BaseModel):
    id: UUID
    reportDate: dt.date
    totalSales: float
    representativeName: Optional[str]
    created_at: dt.datetime
    items: List[DailySalesItem]
