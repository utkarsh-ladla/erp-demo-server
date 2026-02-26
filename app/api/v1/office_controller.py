from datetime import date
import os
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse, Response

from app.crud.office_crud import (
    attendance_report,
    calculate_salary,
    create_attendance,
    create_employee,
    create_leave,
    create_office_expense,
    create_salary_record,
    expense_report,
    format_csv,
    get_absolute_path,
    get_document,
    get_employee,
    get_leave,
    leave_report,
    list_attendance,
    list_documents,
    list_employees,
    list_leaves,
    list_office_expenses,
    list_salary_records,
    salary_summary_report,
    save_document,
    update_attendance,
    update_employee,
    update_leave_status,
    update_office_expense,
    create_dealer_tracking,
    list_dealer_tracking,
    create_monthly_target,
    list_monthly_targets,
    create_daily_sales_report,
    list_daily_sales_reports,
)
from app.middlewares.auth_middleware import require_role, require_admin_mediamode
from app.schemas.office_schema import (
    AttendanceCreate,
    AttendanceResponse,
    AttendanceUpdate,
    DocumentResponse,
    EmployeeCreate,
    EmployeeResponse,
    EmployeeStatus,
    EmployeeUpdate,
    ExpenseCreate,
    ExpenseResponse,
    ExpenseUpdate,
    LeaveCreate,
    LeaveResponse,
    LeaveStatusUpdate,
    SalaryCalculationRequest,
    SalaryRecordCreate,
    SalaryRecordResponse,
    DealerTrackingCreate,
    DealerTrackingResponse,
    MonthlyTargetCreate,
    MonthlyTargetResponse,
    DailySalesReportCreate,
    DailySalesReportResponse,
)

router = APIRouter(prefix="/office", tags=["Office / HR"])
role_guard = require_role(["super_admin", "office_admin"])
media_guard = require_admin_mediamode


@router.get("/media/{file_path:path}")
def serve_employee_media(
    file_path: str, 
    download: bool = Query(False),
    current_user: Dict[str, Any] = Depends(media_guard)
):
    """
    Serves employee documents (photos, ID cards) after authorization.
    Supports token in Authorization header or 'token' query parameter.
    If 'download=true' is passed, it forces a file download.
    """
    abs_path = get_absolute_path(file_path)
    if not os.path.exists(abs_path):
        raise HTTPException(status_code=404, detail="File not found")
    
    # Optional: restrict to office_documents folder for extra security
    if "office_documents" not in file_path:
         raise HTTPException(status_code=403, detail="Unauthorized path")

    if download:
        filename = os.path.basename(abs_path)
        return FileResponse(abs_path, filename=filename, content_disposition_type="attachment")
    
    return FileResponse(abs_path)


@router.get("/employees", response_model=List[EmployeeResponse])
def get_employees(search: Optional[str] = Query(None), current_user: Dict[str, Any] = Depends(role_guard)):
    return list_employees(search)


@router.post("/employees", response_model=EmployeeResponse, status_code=201)
def add_employee(
    employeeName: str = Form(...),
    employeeId: str = Form(...),
    department: Optional[str] = Form(None),
    role: str = Form(...),
    mobileNumber: Optional[str] = Form(None),
    email: Optional[str] = Form(None),
    joiningDate: date = Form(...),
    salary: float = Form(...),
    status: EmployeeStatus = Form(EmployeeStatus.active),
    createPortalLogin: bool = Form(False),
    password: Optional[str] = Form(None),
    photo: Optional[UploadFile] = File(None),
    idCard: Optional[UploadFile] = File(None),
    current_user: Dict[str, Any] = Depends(role_guard)
):
    try:
        # Construct payload manually since we're using Form
        payload = EmployeeCreate(
            employeeName=employeeName,
            employeeId=employeeId,
            department=department,
            role=role,
            mobileNumber=mobileNumber,
            email=email,
            joiningDate=joiningDate,
            salary=salary,
            status=status,
            createPortalLogin=createPortalLogin,
            password=password
        )
        result = create_employee(payload, photo, idCard)
        if not result:
            raise HTTPException(status_code=400, detail="Unable to create employee")
        return result
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/employees/{employee_id}", response_model=EmployeeResponse)
def get_employee_by_id(employee_id: str, current_user: Dict[str, Any] = Depends(role_guard)):
    result = get_employee(employee_id)
    if not result:
        raise HTTPException(status_code=404, detail="Employee not found")
    return result


@router.post("/employees/{employee_id}/photo", response_model=DocumentResponse, status_code=201)
def upload_employee_photo(
    employee_id: str,
    file: UploadFile = File(...),
    current_user: Dict[str, Any] = Depends(role_guard),
):
    """Specific endpoint for uploading an employee photo."""
    try:
        result = save_document(employee_id, "photo", file)
        if not result:
            raise HTTPException(status_code=400, detail="Upload failed")
        result["downloadUrl"] = f"/api/v1/office/documents/{result['id']}/download"
        return result
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/employees/{employee_id}/idcard", response_model=DocumentResponse, status_code=201)
def upload_employee_idcard(
    employee_id: str,
    file: UploadFile = File(...),
    current_user: Dict[str, Any] = Depends(role_guard),
):
    """Specific endpoint for uploading an employee ID Card."""
    try:
        result = save_document(employee_id, "id_card", file)
        if not result:
            raise HTTPException(status_code=400, detail="Upload failed")
        result["downloadUrl"] = f"/api/v1/office/documents/{result['id']}/download"
        return result
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.patch("/employees/{employee_id}", response_model=EmployeeResponse)
def patch_employee(employee_id: str, payload: EmployeeUpdate, current_user: Dict[str, Any] = Depends(role_guard)):
    result = update_employee(employee_id, payload)
    if not result:
        raise HTTPException(status_code=404, detail="Employee not found")
    return result


@router.post("/attendance", response_model=AttendanceResponse, status_code=201)
def mark_attendance(payload: AttendanceCreate, current_user: Dict[str, Any] = Depends(role_guard)):
    try:
        result = create_attendance(payload)
        return result
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/attendance", response_model=List[AttendanceResponse])
def get_attendance(
    fromDate: Optional[date] = Query(None),
    toDate: Optional[date] = Query(None),
    department: Optional[str] = Query(None),
    employeeId: Optional[str] = Query(None),
    search: Optional[str] = Query(None),
    current_user: Dict[str, Any] = Depends(role_guard),
):
    return list_attendance(fromDate, toDate, department, employeeId, search)


@router.patch("/attendance/{record_id}", response_model=AttendanceResponse)
def patch_attendance(record_id: str, payload: AttendanceUpdate, current_user: Dict[str, Any] = Depends(role_guard)):
    try:
        result = update_attendance(record_id, payload)
        if not result:
            raise HTTPException(status_code=404, detail="Attendance record not found")
        return result
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        # If it's already an HTTPException (re-raised or from execute_query), just re-raise
        if isinstance(e, HTTPException):
            raise e
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/leaves", response_model=LeaveResponse, status_code=201)
def request_leave(payload: LeaveCreate, current_user: Dict[str, Any] = Depends(role_guard)):
    try:
        return create_leave(payload)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/leaves", response_model=List[LeaveResponse])
def get_leaves(
    fromDate: Optional[date] = Query(None),
    toDate: Optional[date] = Query(None),
    employeeId: Optional[str] = Query(None),
    status: Optional[str] = Query(None),
    search: Optional[str] = Query(None),
    current_user: Dict[str, Any] = Depends(role_guard),
):
    return list_leaves(fromDate, toDate, employeeId, status, search)


@router.patch("/leaves/{record_id}/status", response_model=LeaveResponse)
def patch_leave_status(record_id: str, payload: LeaveStatusUpdate, current_user: Dict[str, Any] = Depends(role_guard)):
    result = update_leave_status(record_id, payload.approvalStatus.value)
    if not result:
        raise HTTPException(status_code=404, detail="Leave request not found")
    return result


@router.get("/leaves/{record_id}", response_model=LeaveResponse)
def get_leave_by_id(record_id: str, current_user: Dict[str, Any] = Depends(role_guard)):
    result = get_leave(record_id)
    if not result:
        raise HTTPException(status_code=404, detail="Leave request not found")
    return result


@router.post("/salary/calculate")
def calculate_salary_endpoint(payload: SalaryCalculationRequest, current_user: Dict[str, Any] = Depends(role_guard)):
    try:
        return calculate_salary(payload)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/salary-records", response_model=SalaryRecordResponse, status_code=201)
def add_salary_record(payload: SalaryRecordCreate, current_user: Dict[str, Any] = Depends(role_guard)):
    try:
        return create_salary_record(payload)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/salary-records", response_model=List[SalaryRecordResponse])
def get_salary_records(month: Optional[str] = Query(None), employeeId: Optional[str] = Query(None), search: Optional[str] = Query(None), current_user: Dict[str, Any] = Depends(role_guard)):
    return list_salary_records(month, employeeId, search)


@router.post("/expenses", response_model=ExpenseResponse, status_code=201)
def add_expense(payload: ExpenseCreate, current_user: Dict[str, Any] = Depends(role_guard)):
    try:
        return create_office_expense(payload)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/expenses", response_model=List[ExpenseResponse])
def get_expenses(
    fromDate: Optional[date] = Query(None),
    toDate: Optional[date] = Query(None),
    expenseType: Optional[str] = Query(None),
    search: Optional[str] = Query(None),
    current_user: Dict[str, Any] = Depends(role_guard),
):
    return list_office_expenses(fromDate, toDate, expenseType, search)


@router.patch("/expenses/{record_id}", response_model=ExpenseResponse)
def patch_expense(record_id: str, payload: ExpenseUpdate, current_user: Dict[str, Any] = Depends(role_guard)):
    result = update_office_expense(record_id, payload)
    if not result:
        raise HTTPException(status_code=404, detail="Expense record not found")
    return result


@router.post("/documents", response_model=DocumentResponse, status_code=201)
def upload_document(
    employeeId: str = Form(...),
    uploadType: str = Form(...),
    file: UploadFile = File(...),
    current_user: Dict[str, Any] = Depends(role_guard),
):
    try:
        result = save_document(employeeId, uploadType, file)
        if not result:
            raise HTTPException(status_code=400, detail="Upload failed")
        result["downloadUrl"] = f"/api/v1/office/documents/{result['id']}/download"
        return result
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/documents", response_model=List[DocumentResponse])
def get_documents(employeeId: Optional[str] = Query(None), uploadType: Optional[str] = Query(None), search: Optional[str] = Query(None), current_user: Dict[str, Any] = Depends(role_guard)):
    rows = list_documents(employeeId, uploadType, search)
    for row in rows:
        row["downloadUrl"] = f"/api/v1/office/documents/{row['id']}/download"
        # fileUrl is already handled in CRUD list_documents
    return rows


@router.get("/documents/{record_id}/download")
def download_document(record_id: str, current_user: Dict[str, Any] = Depends(role_guard)):
    doc = get_document(record_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    return FileResponse(path=get_absolute_path(doc["file_path"]), filename=doc["file_name"], media_type=doc.get("file_type") or "application/octet-stream")


@router.get("/reports/attendance")
def get_attendance_report(fromDate: Optional[date] = Query(None), toDate: Optional[date] = Query(None), department: Optional[str] = Query(None), current_user: Dict[str, Any] = Depends(role_guard)):
    return attendance_report(fromDate, toDate, department)


@router.get("/reports/leaves")
def get_leave_report(fromDate: Optional[date] = Query(None), toDate: Optional[date] = Query(None), status: Optional[str] = Query(None), current_user: Dict[str, Any] = Depends(role_guard)):
    return leave_report(fromDate, toDate, status)


@router.get("/reports/salary-summary")
def get_salary_summary_report(fromDate: Optional[date] = Query(None), toDate: Optional[date] = Query(None), current_user: Dict[str, Any] = Depends(role_guard)):
    return salary_summary_report(fromDate, toDate)


@router.get("/reports/expenses")
def get_expense_report(fromDate: Optional[date] = Query(None), toDate: Optional[date] = Query(None), expenseType: Optional[str] = Query(None), current_user: Dict[str, Any] = Depends(role_guard)):
    return expense_report(fromDate, toDate, expenseType)


@router.get("/reports/attendance/export")
def export_attendance(format: str = Query("csv", pattern="^(csv|xlsx)$"), fromDate: Optional[date] = Query(None), toDate: Optional[date] = Query(None), department: Optional[str] = Query(None), current_user: Dict[str, Any] = Depends(role_guard)):
    data = attendance_report(fromDate, toDate, department)
    media = "text/csv" if format == "csv" else "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    return Response(content=format_csv(data), media_type=media, headers={"Content-Disposition": f"attachment; filename=attendance.{format}"})


@router.get("/reports/expenses/export")
def export_expenses(format: str = Query("csv", pattern="^(csv|xlsx)$"), fromDate: Optional[date] = Query(None), toDate: Optional[date] = Query(None), expenseType: Optional[str] = Query(None), current_user: Dict[str, Any] = Depends(role_guard)):
    data = expense_report(fromDate, toDate, expenseType)
    media = "text/csv" if format == "csv" else "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    return Response(content=format_csv(data), media_type=media, headers={"Content-Disposition": f"attachment; filename=expenses.{format}"})


@router.post("/dealer-tracking", response_model=DealerTrackingResponse, status_code=201)
def add_dealer_tracking(payload: DealerTrackingCreate, current_user: Dict[str, Any] = Depends(role_guard)):
    try:
        return create_dealer_tracking(payload)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/dealer-tracking", response_model=List[DealerTrackingResponse])
def get_dealer_trackings(search: Optional[str] = Query(None), current_user: Dict[str, Any] = Depends(role_guard)):
    return list_dealer_tracking(search)


@router.post("/monthly-targets", response_model=MonthlyTargetResponse, status_code=201)
def add_monthly_target(payload: MonthlyTargetCreate, current_user: Dict[str, Any] = Depends(role_guard)):
    try:
        return create_monthly_target(payload)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/monthly-targets", response_model=List[MonthlyTargetResponse])
def get_monthly_targets(search: Optional[str] = Query(None), current_user: Dict[str, Any] = Depends(role_guard)):
    return list_monthly_targets(search)


@router.post("/daily-sales", response_model=DailySalesReportResponse, status_code=201)
def add_daily_sales_report(payload: DailySalesReportCreate, current_user: Dict[str, Any] = Depends(role_guard)):
    try:
        return create_daily_sales_report(payload)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/daily-sales", response_model=List[DailySalesReportResponse])
def get_daily_sales_reports(search: Optional[str] = Query(None), current_user: Dict[str, Any] = Depends(role_guard)):
    return list_daily_sales_reports(search)
