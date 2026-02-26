import calendar
import csv
import io
import os
from datetime import date
from typing import Any, Dict, List, Optional, Tuple
from uuid import UUID

from fastapi import UploadFile

from app.core.database import execute_query
from app.schemas.office_schema import (
    AttendanceCreate,
    AttendanceUpdate,
    EmployeeCreate,
    EmployeeUpdate,
    ExpenseCreate,
    ExpenseUpdate,
    LeaveCreate,
    SalaryCalculationRequest,
    SalaryRecordCreate,
)


BASE_DIR = os.path.dirname(os.path.dirname(__file__))
REL_UPLOAD_DIR = "uploads/office_documents"
UPLOAD_ROOT = os.path.join(BASE_DIR, "uploads", "office_documents")


def get_absolute_path(path: str) -> str:
    """Convert relative path from DB to absolute path for file operations."""
    if not path:
        return ""
    # Strip media prefix if present before resolving
    path = strip_media_prefix(path)
    if os.path.isabs(path):
        return path
    return os.path.join(BASE_DIR, path)


def format_media_url(path: str) -> Optional[str]:
    """Ensures media paths have the correct API prefix for the frontend."""
    if not path:
        return None
    
    # If it's already a full URL or blob, return as is
    if path.startswith("blob:") or path.startswith("data:") or path.startswith("http"):
        return path
    
    # Clean slashes first
    path = path.replace("\\", "/")
    
    # Check if it already has the prefix (with or without leading slash)
    if path.startswith("/api/v1/office/media/") or path.startswith("api/v1/office/media/"):
        # Ensure it starts with /
        if not path.startswith("/"):
            path = "/" + path
        return path
        
    # Add prefix, ensuring no double slashes
    return f"/api/v1/office/media/{path.lstrip('/')}"


def strip_media_prefix(path: str) -> Optional[str]:
    """Strips the API prefix before saving to the database or resolving on disk."""
    if not path:
        return None
    # Handle both absolute-looking paths and relative-looking paths from FastAPI
    prefixes = [
        "/api/v1/office/media/", 
        "api/v1/office/media/",
        "/api/v1/office/documents/",
        "api/v1/office/documents/"
    ]
    for prefix in prefixes:
        if path.startswith(prefix):
            # If it's a download URL like /api/v1/office/documents/ID/download, we don't want to strip it
            # because we want to keep it as is if it's already a full URL, 
            # OR we should handle it specifically.
            # Actually, for DB storage, we ONLY want the relative path on disk (uploads/...)
            if "/download" in path:
                return path # Keep as is, handle at formatting layer if needed
            return path[len(prefix):]
    return path


def create_employee(payload: EmployeeCreate, photo: Optional[UploadFile] = None, id_card: Optional[UploadFile] = None) -> Optional[Dict[str, Any]]:
    # Check if employee_id already exists
    existing = get_employee(payload.employeeId)
    if existing:
        raise ValueError(f"Employee with ID '{payload.employeeId}' already exists")

    photo_path = payload.photoPath
    id_card_path = payload.idCardPath

    # Pre-calculate paths if files are provided
    photo_full_path = None
    id_card_full_path = None
    
    if photo and photo.filename:
        # Use basename to prevent path doubling/traversal
        p_name = os.path.basename(photo.filename)
        photo_filename = f"{payload.employeeId}_photo_{p_name}"
        photo_full_path = os.path.join(UPLOAD_ROOT, photo_filename)
        photo_path = f"{REL_UPLOAD_DIR}/{photo_filename}"

    if id_card and id_card.filename:
        # Use basename to prevent path doubling/traversal
        i_name = os.path.basename(id_card.filename)
        id_card_filename = f"{payload.employeeId}_idcard_{i_name}"
        id_card_full_path = os.path.join(UPLOAD_ROOT, id_card_filename)
        id_card_path = f"{REL_UPLOAD_DIR}/{id_card_filename}"

    # 1. Insert Employee First - This ensures we have the record for foreign keys
    query = """
    INSERT INTO office_employees (employee_id, employee_name, department, role_name, mobile_number, joining_date, salary, status, photo_path, id_card_path, email)
    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
    RETURNING id, employee_id AS "employeeId", employee_name AS "employeeName", department, role_name AS role,
              mobile_number AS "mobileNumber", joining_date AS "joiningDate", salary, status, photo_path AS "photoPath", id_card_path AS "idCardPath", email, created_at, updated_at
    """
    rows = execute_query(query, (payload.employeeId, payload.employeeName, payload.department, payload.role, payload.mobileNumber, payload.joiningDate, payload.salary, payload.status.value, photo_path, id_card_path, payload.email))
    
    if not rows:
        return None
    
    employee_result = rows[0]

    # Create portal user if requested
    if payload.createPortalLogin:
        from app.crud.user_crud import get_user_by_identifier, get_user_by_email, create_user, update_user, update_user_password
        from app.schemas.user_schema import UserCreate
        
        username = payload.employeeId
        email = payload.email or f"{username}@system.local"
        
        # Check if user already exists by username or email
        existing_user = get_user_by_identifier(username) or get_user_by_email(email)
        
        try:
            if existing_user:
                # Update existing user info and portal login details
                user_update_data = {
                    "name": payload.employeeName,
                    "email": email,
                    "mobile": payload.mobileNumber,
                    "role": payload.role
                }
                update_user(existing_user['id'], user_update_data)
                if payload.password:
                    update_user_password(existing_user['id'], payload.password)
                print(f"Portal user updated for employee: {payload.employeeId}")
            else:
                # Create new portal user
                user_payload = UserCreate(
                    name=payload.employeeName,
                    email=email,
                    mobile=payload.mobileNumber,
                    username=username,
                    password=payload.password or "Welcome@123",
                    role=payload.role,
                    dealer_code=None
                )
                create_user(user_payload)
                print(f"Portal user created for employee: {payload.employeeId}")
        except Exception as e:
            print(f"Failed to handle portal user for employee {payload.employeeId}: {e}")

    # 2. Save Files and Create Document Records
    os.makedirs(UPLOAD_ROOT, exist_ok=True)
    
    if photo and photo_full_path:
        try:
            content = photo.file.read()
            with open(photo_full_path, "wb") as f:
                f.write(content)
            
            execute_query(
                "INSERT INTO office_documents (employee_id, upload_type, file_name, file_path, file_type, file_size) VALUES (%s, %s, %s, %s, %s, %s)",
                (payload.employeeId, "photo", photo.filename, photo_path, photo.content_type, len(content))
            )
            # Set the web-accessible URL
            employee_result["photoPath"] = format_media_url(photo_path)
        except Exception as e:
            print(f"Failed to save photo: {e}")

    if id_card and id_card_full_path:
        try:
            content = id_card.file.read()
            with open(id_card_full_path, "wb") as f:
                f.write(content)
            
            execute_query(
                "INSERT INTO office_documents (employee_id, upload_type, file_name, file_path, file_type, file_size) VALUES (%s, %s, %s, %s, %s, %s)",
                (payload.employeeId, "id_card", id_card.filename, id_card_path, id_card.content_type, len(content))
            )
            # Set the web-accessible URL
            employee_result["idCardPath"] = format_media_url(id_card_path)
        except Exception as e:
            print(f"Failed to save ID card: {e}")

    return employee_result


def list_employees(search_query: Optional[str] = None) -> List[Dict[str, Any]]:
    query = """
        SELECT id, employee_id AS "employeeId", employee_name AS "employeeName", department, role_name AS role,
               mobile_number AS "mobileNumber", email, joining_date AS "joiningDate", salary, status, photo_path AS "photoPath", id_card_path AS "idCardPath", created_at, updated_at
        FROM office_employees WHERE 1=1
    """
    params = []
    if search_query:
        query += " AND (employee_name ILIKE %s OR employee_id ILIKE %s OR department ILIKE %s OR role_name ILIKE %s)"
        search_term = f"%{search_query}%"
        params.extend([search_term, search_term, search_term, search_term])
    
    query += " ORDER BY created_at DESC"
    rows = execute_query(query, tuple(params) if params else None)
    if rows:
        for row in rows:
            if row.get("photoPath"):
                row["photoPath"] = format_media_url(row["photoPath"])
            if row.get("idCardPath"):
                row["idCardPath"] = format_media_url(row["idCardPath"])
    return rows or []


def get_employee(employee_id: str) -> Optional[Dict[str, Any]]:
    is_uuid = False
    try:
        UUID(employee_id)
        is_uuid = True
    except ValueError:
        pass

    if is_uuid:
        condition = "id = %s"
    else:
        condition = "employee_id = %s"

    rows = execute_query(f"""
        SELECT id, employee_id AS "employeeId", employee_name AS "employeeName", department, role_name AS role,
               mobile_number AS "mobileNumber", email, joining_date AS "joiningDate", salary, status, photo_path AS "photoPath", id_card_path AS "idCardPath", created_at, updated_at
        FROM office_employees WHERE {condition}
    """, (employee_id,))
    
    res = rows[0] if rows else None
    if res:
        if res.get("photoPath"):
            res["photoPath"] = format_media_url(res["photoPath"])
        if res.get("idCardPath"):
            res["idCardPath"] = format_media_url(res["idCardPath"])
    return res



def update_employee(employee_id: str, payload: EmployeeUpdate) -> Optional[Dict[str, Any]]:
    mapping = {
        "employeeName": "employee_name",
        "department": "department",
        "role": "role_name",
        "mobileNumber": "mobile_number",
        "joiningDate": "joining_date",
        "salary": "salary",
        "status": "status",
        "photoPath": "photo_path",
        "idCardPath": "id_card_path",
        "email": "email",
    }
    update_fields: List[str] = []
    values: List[Any] = []
    for key, col in mapping.items():
        if not hasattr(payload, key):
            continue
        value = getattr(payload, key)
        if value is not None:
            # Strip prefix for path fields to store only relative path in DB
            if key in ["photoPath", "idCardPath"]:
                # If the value is a download URL from our own API, skip updating it.
                if "/documents/" in str(value) and "/download" in str(value):
                    continue
                if str(value).startswith("blob:") or str(value).startswith("data:"):
                    continue
                cleaned_value = str(value)
                if cleaned_value.count("uploads/office_documents/") > 1:
                    parts = cleaned_value.split("uploads/office_documents/")
                    cleaned_value = "uploads/office_documents/" + parts[-1]
                    value = cleaned_value
                value = strip_media_prefix(value)
            
            update_fields.append(f"{col} = %s")
            values.append(value.value if hasattr(value, "value") else value)

    if not update_fields:
        res = get_employee(employee_id)
    else:
        values.append(employee_id)
        is_uuid = False
        try:
            from uuid import UUID
            UUID(employee_id)
            is_uuid = True
        except ValueError:
            pass

        condition = "id = %s" if is_uuid else "employee_id = %s"
        rows = execute_query(
            f"""
            UPDATE office_employees
            SET {', '.join(update_fields)}, updated_at = CURRENT_TIMESTAMP
            WHERE {condition}
            RETURNING id, employee_id AS "employeeId", employee_name AS "employeeName", department, role_name AS role,
                      mobile_number AS "mobileNumber", email, joining_date AS "joiningDate", salary, status, photo_path AS "photoPath", id_card_path AS "idCardPath", created_at, updated_at
            """,
            tuple(values),
        )
        res = rows[0] if rows else None

    # Handle portal user creation/update
    if res and getattr(payload, 'createPortalLogin', False):
        username = res.get('employeeId')
        email = res.get('email') or f"{username}@system.local"
        from app.crud.user_crud import get_user_by_identifier, get_user_by_email, create_user, update_user, update_user_password
        from app.schemas.user_schema import UserCreate
        
        # Check if user already exists by username or email
        existing_user = get_user_by_identifier(username) or get_user_by_email(email)
        
        try:
            if existing_user:
                # Update existing user info and portal login details
                user_update_data = {
                    "name": res.get('employeeName'),
                    "email": email,
                    "mobile": res.get('mobileNumber'),
                    "role": res.get('role')
                }
                update_user(existing_user['id'], user_update_data)
                if getattr(payload, 'password', None):
                    update_user_password(existing_user['id'], payload.password)
                print(f"Portal user linked and updated for employee: {username}")
            else:
                # Create new portal user
                user_payload = UserCreate(
                    name=res.get('employeeName'),
                    email=email,
                    mobile=res.get('mobileNumber'),
                    username=username,
                    password=getattr(payload, 'password', None) or "Welcome@123",
                    role=res.get('role'),
                    dealer_code=None
                )
                create_user(user_payload)
                print(f"Portal user created for employee: {username}")
        except Exception as e:
            print(f"Failed to handle portal user update for employee {username}: {e}")

    if res:
        if res.get("photoPath"):
            res["photoPath"] = format_media_url(res["photoPath"])
        if res.get("idCardPath"):
            res["idCardPath"] = format_media_url(res["idCardPath"])
    return res


def create_attendance(payload: AttendanceCreate) -> Dict[str, Any]:
    # Check if attendance already exists for this date
    existing = execute_query("SELECT id FROM office_attendance WHERE employee_id = %s AND attendance_date = %s", (payload.employeeId, payload.date))
    if existing:
        raise ValueError(f"Attendance already marked for employee {payload.employeeId} on {payload.date}")

    department = payload.department
    if not department:
        emp_data = execute_query("SELECT department FROM office_employees WHERE employee_id = %s", (payload.employeeId,))
        if emp_data and emp_data[0].get("department"):
            department = emp_data[0]["department"]
        else:
            department = "General"
    
    # Final safety check
    if not department:
        department = "General"

    query = """
    INSERT INTO office_attendance (employee_id, attendance_date, status, department, check_in, check_out, is_half_day)
    VALUES (%s, %s, %s, %s, %s, %s, %s)
    RETURNING id, employee_id AS "employeeId", attendance_date AS date, status, department, check_in AS "checkIn", check_out AS "checkOut", is_half_day AS "isHalfDay", created_at, updated_at
    """
    rows = execute_query(query, (payload.employeeId, payload.date, payload.status.value, department, payload.checkIn, payload.checkOut, payload.isHalfDay))
    return rows[0] if rows else {}


def list_attendance(from_date: Optional[date] = None, to_date: Optional[date] = None, department: Optional[str] = None, employee_id: Optional[str] = None, search: Optional[str] = None) -> List[Dict[str, Any]]:
    query = """
    SELECT a.id, a.employee_id AS "employeeId", e.employee_name AS "employeeName", a.attendance_date AS "date", a.status, a.department,
           a.check_in AS "checkIn", a.check_out AS "checkOut", a.is_half_day AS "isHalfDay", a.created_at, a.updated_at
    FROM office_attendance a
    JOIN office_employees e ON a.employee_id = e.employee_id
    WHERE 1=1
    """
    params = []
    if from_date:
        query += " AND a.attendance_date >= %s"
        params.append(from_date)
    if to_date:
        query += " AND a.attendance_date <= %s"
        params.append(to_date)
    if department:
        query += " AND a.department = %s"
        params.append(department)
    if employee_id:
        query += " AND a.employee_id = %s"
        params.append(employee_id)
    if search:
        query += " AND (e.employee_name ILIKE %s OR a.employee_id ILIKE %s)"
        search_term = f"%{search}%"
        params.extend([search_term, search_term])
    
    query += " ORDER BY a.attendance_date DESC"
    return execute_query(query, tuple(params))


def update_attendance(record_id: str, payload: AttendanceUpdate) -> Optional[Dict[str, Any]]:
    mapping = {
        "attendanceDate": "attendance_date",
        "status": "status",
        "department": "department",
        "checkIn": "check_in",
        "checkOut": "check_out",
        "isHalfDay": "is_half_day",
    }
    update_fields = []
    values = []
    for key, col in mapping.items():
        val = getattr(payload, key)
        if val is not None:
            update_fields.append(f"{col} = %s")
            values.append(val.value if hasattr(val, "value") else val)
    
    if not update_fields:
        return None
    
    values.append(record_id)
    query = f"""
    UPDATE office_attendance SET {', '.join(update_fields)}, updated_at = CURRENT_TIMESTAMP
    WHERE id = %s
    RETURNING id, employee_id AS "employeeId", attendance_date AS date, status, department, check_in AS "checkIn", check_out AS "checkOut", is_half_day AS "isHalfDay", created_at, updated_at
    """
    rows = execute_query(query, tuple(values))
    return rows[0] if rows else None


def create_leave(payload: LeaveCreate) -> Dict[str, Any]:
    query = """
    INSERT INTO office_leaves (employee_id, leave_type, from_date, to_date, reason)
    VALUES (%s, %s, %s, %s, %s)
    RETURNING id, employee_id AS "employeeId", leave_type AS "leaveType", from_date AS "fromDate", to_date AS "toDate", reason, approval_status AS "approvalStatus", created_at, updated_at
    """
    rows = execute_query(query, (payload.employeeId, payload.leaveType, payload.fromDate, payload.toDate, payload.reason))
    return rows[0] if rows else {}


def list_leaves(from_date: Optional[date] = None, to_date: Optional[date] = None, employee_id: Optional[str] = None, status: Optional[str] = None, search: Optional[str] = None) -> List[Dict[str, Any]]:
    query = """
    SELECT l.id, l.employee_id AS "employeeId", e.employee_name AS "employeeName", l.leave_type AS "leaveType",
           l.from_date AS "fromDate", l.to_date AS "toDate", l.reason, l.approval_status AS "approvalStatus", l.created_at, l.updated_at
    FROM office_leaves l
    JOIN office_employees e ON l.employee_id = e.employee_id
    WHERE 1=1
    """
    params = []
    if from_date:
        query += " AND l.from_date >= %s"
        params.append(from_date)
    if to_date:
        query += " AND l.to_date <= %s"
        params.append(to_date)
    if employee_id:
        query += " AND l.employee_id = %s"
        params.append(employee_id)
    if status:
        query += " AND l.approval_status = %s"
        params.append(status)
    if search:
        query += " AND (e.employee_name ILIKE %s OR l.employee_id ILIKE %s)"
        search_term = f"%{search}%"
        params.extend([search_term, search_term])
    
    query += " ORDER BY l.from_date DESC"
    return execute_query(query, tuple(params))


def get_leave(record_id: str) -> Optional[Dict[str, Any]]:
    query = """
    SELECT l.id, l.employee_id AS "employeeId", e.employee_name AS "employeeName", l.leave_type AS "leaveType",
           l.from_date AS "fromDate", l.to_date AS "toDate", l.reason, l.approval_status AS "approvalStatus", l.created_at, l.updated_at
    FROM office_leaves l
    JOIN office_employees e ON l.employee_id = e.employee_id
    WHERE l.id = %s
    """
    rows = execute_query(query, (record_id,))
    return rows[0] if rows else None


def update_leave_status(record_id: str, status: str) -> Optional[Dict[str, Any]]:
    query = """
    UPDATE office_leaves SET approval_status = %s, updated_at = CURRENT_TIMESTAMP
    WHERE id = %s
    """
    execute_query(query, (status, record_id))
    return get_leave(record_id)


def calculate_salary(payload: SalaryCalculationRequest) -> Dict[str, Any]:
    employee = get_employee(payload.employeeId)
    if not employee:
        raise ValueError("Employee not found")
    
    year, month = map(int, payload.month.split("-"))
    _, num_days = calendar.monthrange(year, month)
    
    # Count attendance
    attendance_query = """
    SELECT status, is_half_day FROM office_attendance
    WHERE employee_id = %s AND EXTRACT(YEAR FROM attendance_date) = %s AND EXTRACT(MONTH FROM attendance_date) = %s
    """
    attendance_rows = execute_query(attendance_query, (payload.employeeId, year, month))
    
    present_full_days = 0
    half_days = 0
    absent_days = 0
    for row in attendance_rows:
        if row["status"] == "Present":
            if row.get("is_half_day"):
                half_days += 1
            else:
                present_full_days += 1
        elif row["status"] == "Half Day":
            half_days += 1
        elif row["status"] == "Absent":
            absent_days += 1
        elif row["status"] == "Holiday":
            present_full_days += 1
            
    # Count leaves from approved leave requests
    leave_query = """
    SELECT SUM(to_date - from_date + 1) as leave_count FROM office_leaves
    WHERE employee_id = %s AND approval_status = 'Approved'
    AND (
        (EXTRACT(YEAR FROM from_date) = %s AND EXTRACT(MONTH FROM from_date) = %s)
        OR (EXTRACT(YEAR FROM to_date) = %s AND EXTRACT(MONTH FROM to_date) = %s)
    )
    """
    leave_rows = execute_query(leave_query, (payload.employeeId, year, month, year, month))
    leaves_taken = float(leave_rows[0]["leave_count"] or 0)
    
    # Also count status='Leave' from attendance table (if any)
    attendance_leave_query = "SELECT COUNT(*) as count FROM office_attendance WHERE employee_id = %s AND status = 'Leave' AND EXTRACT(YEAR FROM attendance_date) = %s AND EXTRACT(MONTH FROM attendance_date) = %s"
    att_leave_rows = execute_query(attendance_leave_query, (payload.employeeId, year, month))
    leaves_taken += float(att_leave_rows[0]["count"] or 0)

    fixed_salary = payload.fixedSalary if payload.fixedSalary is not None else employee["salary"]
    
    # Total effective working days = Full Days + (0.5 * Half Days)
    effective_attendance = float(present_full_days) + (0.5 * float(half_days))
    
    # Salary Calculation Logic: (Base Salary / Total Month Days) * Effective Attendance
    # Deductions are subtracted at the end.
    if num_days > 0:
        base_calculated = (fixed_salary / num_days) * effective_attendance
        calculated_salary = base_calculated - payload.deductions
    else:
        calculated_salary = 0

    return {
        "employeeId": payload.employeeId,
        "employeeName": employee["employeeName"],
        "month": payload.month,
        "fixedSalary": float(fixed_salary),
        "deductions": float(payload.deductions),
        "presentDays": float(effective_attendance),
        "fullPresentDays": int(present_full_days),
        "halfDays": int(half_days),
        "absentDays": int(absent_days),
        "leavesTaken": leaves_taken,
        "workingDays": num_days,
        "calculatedSalary": round(max(0, float(calculated_salary)), 2),
        "status": "Generated"
    }


def create_salary_record(payload: SalaryRecordCreate) -> Dict[str, Any]:
    # Check if entry already exists
    existing = execute_query("SELECT id FROM office_salary_records WHERE employee_id = %s AND month_key = %s", (payload.employeeId, payload.month))
    
    if existing:
        # Perform UPDATE if it already exists
        query = """
        UPDATE office_salary_records 
        SET fixed_salary = %s, deductions = %s, present_days = %s, working_days = %s, 
            calculated_salary = %s, half_days = %s, leaves_taken = %s, status = %s
        WHERE employee_id = %s AND month_key = %s
        RETURNING id, employee_id AS "employeeId", month_key AS "month", fixed_salary AS "fixedSalary", deductions, present_days AS "presentDays", working_days AS "workingDays", 
                  calculated_salary AS "calculatedSalary", half_days AS "halfDays", leaves_taken AS "leavesTaken", status, created_at
        """
        rows = execute_query(query, (payload.fixedSalary, payload.deductions, payload.presentDays, payload.workingDays, payload.calculatedSalary, payload.halfDays, payload.leavesTaken, payload.status, payload.employeeId, payload.month))
    else:
        # Perform INSERT if it's new
        query = """
        INSERT INTO office_salary_records (employee_id, month_key, fixed_salary, deductions, present_days, working_days, calculated_salary, half_days, leaves_taken, status)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        RETURNING id, employee_id AS "employeeId", month_key AS "month", fixed_salary AS "fixedSalary", deductions, present_days AS "presentDays", working_days AS "workingDays", 
                  calculated_salary AS "calculatedSalary", half_days AS "halfDays", leaves_taken AS "leavesTaken", status, created_at
        """
        rows = execute_query(query, (payload.employeeId, payload.month, payload.fixedSalary, payload.deductions, payload.presentDays, payload.workingDays, payload.calculatedSalary, payload.halfDays, payload.leavesTaken, payload.status))
    
    return rows[0] if rows else {}


def list_salary_records(month: Optional[str] = None, employee_id: Optional[str] = None, search: Optional[str] = None) -> List[Dict[str, Any]]:
    query = """
    SELECT sr.id, sr.employee_id AS "employeeId", e.employee_name AS "employeeName", sr.month_key AS "month", sr.fixed_salary AS "fixedSalary",
           sr.deductions, sr.present_days AS "presentDays", sr.working_days AS "workingDays", sr.calculated_salary AS "calculatedSalary",
           sr.half_days AS "halfDays", sr.leaves_taken AS "leavesTaken", sr.status, sr.created_at
    FROM office_salary_records sr
    JOIN office_employees e ON sr.employee_id = e.employee_id
    WHERE 1=1
    """
    params = []
    if month:
        query += " AND sr.month_key = %s"
        params.append(month)
    if employee_id:
        query += " AND sr.employee_id = %s"
        params.append(employee_id)
    if search:
        query += " AND (e.employee_name ILIKE %s OR sr.employee_id ILIKE %s)"
        search_term = f"%{search}%"
        params.extend([search_term, search_term])
        
    query += " ORDER BY sr.month_key DESC"
    return execute_query(query, tuple(params))


def create_office_expense(payload: ExpenseCreate) -> Dict[str, Any]:
    query = """
    INSERT INTO office_expenses (expense_type, amount, expense_date, remarks)
    VALUES (%s, %s, %s, %s)
    RETURNING id, expense_type AS "expenseType", amount, expense_date AS "date", remarks, created_at, updated_at
    """
    rows = execute_query(query, (payload.expenseType, payload.amount, payload.date, payload.remarks))
    return rows[0] if rows else {}


def list_office_expenses(from_date: Optional[date] = None, to_date: Optional[date] = None, expense_type: Optional[str] = None, search: Optional[str] = None) -> List[Dict[str, Any]]:
    query = "SELECT id, expense_type AS \"expenseType\", amount, expense_date AS \"date\", remarks, created_at, updated_at FROM office_expenses WHERE 1=1"
    params = []
    if from_date:
        query += " AND expense_date >= %s"
        params.append(from_date)
    if to_date:
        query += " AND expense_date <= %s"
        params.append(to_date)
    if expense_type:
        query += " AND expense_type = %s"
        params.append(expense_type)
    if search:
        query += " AND (expense_type ILIKE %s OR remarks ILIKE %s)"
        search_term = f"%{search}%"
        params.extend([search_term, search_term])
    
    query += " ORDER BY expense_date DESC"
    return execute_query(query, tuple(params))


def update_office_expense(record_id: str, payload: ExpenseUpdate) -> Optional[Dict[str, Any]]:
    mapping = {
        "expenseType": "expense_type",
        "amount": "amount",
        "expenseDate": "expense_date",
        "remarks": "remarks",
    }
    update_fields = []
    values = []
    for key, col in mapping.items():
        val = getattr(payload, key)
        if val is not None:
            update_fields.append(f"{col} = %s")
            values.append(val)
    
    if not update_fields:
        return None
        
    values.append(record_id)
    query = f"""
    UPDATE office_expenses SET {', '.join(update_fields)}, updated_at = CURRENT_TIMESTAMP
    WHERE id = %s
    RETURNING id, expense_type AS "expenseType", amount, expense_date AS "date", remarks, created_at, updated_at
    """
    rows = execute_query(query, tuple(values))
    return rows[0] if rows else None


def save_document(employee_id: str, upload_type: str, upload: UploadFile) -> Optional[Dict[str, Any]]:
    # Verify employee exists before saving file
    employee = get_employee(employee_id)
    if not employee:
        print(f"DEBUG: Employee not found in save_document for ID: {employee_id}")
        raise ValueError(f"Employee with ID '{employee_id}' not found")
    
    # Use the internal ID and employee_id for database updates
    internal_id = employee['id']
    readable_id = employee['employeeId']

    os.makedirs(UPLOAD_ROOT, exist_ok=True)
    # Ensure original_name is just the file name, no paths
    original_name = os.path.basename(upload.filename or "file")
    disk_name = f"{employee_id}_{upload_type}_{original_name}"
    abs_path = os.path.join(UPLOAD_ROOT, disk_name)
    # Always use forward slashes for the relative path in the database
    rel_path = f"{REL_UPLOAD_DIR}/{disk_name}"
    
    content = upload.file.read()
    with open(abs_path, "wb") as f:
        f.write(content)

    rows = execute_query(
        """
        INSERT INTO office_documents (employee_id, upload_type, file_name, file_path, file_type, file_size)
        VALUES (%s, %s, %s, %s, %s, %s)
        RETURNING id, employee_id AS "employeeId", upload_type AS "uploadType", file_name AS "fileName", file_type AS "fileType",
                  file_size AS "fileSize", created_at
        """,
        (employee_id, upload_type, original_name, rel_path, upload.content_type, len(content)),
    )
    
    if rows:
        res = rows[0]
        # Calculate the accessible web URL
        res["fileUrl"] = format_media_url(rel_path)
        # Also update the employee record if it’s a photo or id_card
        if upload_type in ["photo", "id_card"]:
            col = "photo_path" if upload_type == "photo" else "id_card_path"
            # Update by internal UUID to be safe
            execute_query(f"UPDATE office_employees SET {col} = %s WHERE id = %s", (strip_media_prefix(rel_path), internal_id))
        return res
    return None


def list_documents(employee_id: Optional[str], upload_type: Optional[str], search_query: Optional[str] = None) -> List[Dict[str, Any]]:
    query = """
        SELECT d.id, d.employee_id AS "employeeId", e.employee_name AS "employeeName", d.upload_type AS "uploadType", d.file_name AS "fileName", d.file_path AS "filePath", d.file_type AS "fileType",
               d.file_size AS "fileSize", d.created_at
        FROM office_documents d
        LEFT JOIN office_employees e ON d.employee_id = e.employee_id
        WHERE 1=1
    """
    params: List[Any] = []
    if employee_id:
        query += " AND d.employee_id = %s"
        params.append(employee_id)
    if upload_type:
        query += " AND d.upload_type = %s"
        params.append(upload_type)
    if search_query:
        query += " AND (d.file_name ILIKE %s OR e.employee_name ILIKE %s OR d.employee_id ILIKE %s)"
        search_term = f"%{search_query}%"
        params.extend([search_term, search_term, search_term])
        
    query += " ORDER BY d.created_at DESC"
    rows = execute_query(query, tuple(params))
    if rows:
        for row in rows:
            if row.get("filePath"):
                row["fileUrl"] = format_media_url(row['filePath'])
    return rows or []


def get_document(record_id: str) -> Optional[Dict[str, Any]]:
    rows = execute_query("SELECT * FROM office_documents WHERE id = %s", (record_id,))
    return rows[0] if rows else None


def format_csv(rows: List[Dict[str, Any]]) -> bytes:
    if not rows:
        return b""
    output = io.StringIO()
    if rows:
        writer = csv.DictWriter(output, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
    return output.getvalue().encode('utf-8')


def attendance_report(from_date: Optional[date], to_date: Optional[date], department: Optional[str]) -> List[Dict[str, Any]]:
    query = """
        SELECT a.id, a.employee_id AS "employeeId", e.employee_name AS "employeeName", a.date, a.status, e.department,
               a.check_in AS "checkIn", a.check_out AS "checkOut", a.is_half_day AS "isHalfDay"
        FROM office_attendance a
        JOIN office_employees e ON a.employee_id = e.employee_id
        WHERE 1=1
    """
    params = []
    if from_date:
        query += " AND a.date >= %s"
        params.append(from_date)
    if to_date:
        query += " AND a.date <= %s"
        params.append(to_date)
    if department:
        query += " AND e.department = %s"
        params.append(department)
    
    query += " ORDER BY a.date DESC"
    return execute_query(query, tuple(params))


def leave_report(from_date: Optional[date], to_date: Optional[date], status: Optional[str]) -> List[Dict[str, Any]]:
    query = """
        SELECT l.id, l.employee_id AS "employeeId", e.employee_name AS "employeeName", l.leave_type AS "leaveType",
               l.from_date AS "fromDate", l.to_date AS "toDate", l.reason, l.status AS "approvalStatus"
        FROM office_leaves l
        JOIN office_employees e ON l.employee_id = e.employee_id
        WHERE 1=1
    """
    params = []
    if from_date:
        query += " AND l.from_date >= %s"
        params.append(from_date)
    if to_date:
        query += " AND l.to_date <= %s"
        params.append(to_date)
    if status:
        query += " AND l.status = %s"
        params.append(status)
    
    query += " ORDER BY l.from_date DESC"
    return execute_query(query, tuple(params))


def expense_report(from_date: Optional[date], to_date: Optional[date], expense_type: Optional[str]) -> List[Dict[str, Any]]:
    query = "SELECT * FROM office_expenses WHERE 1=1"
    params = []
    if from_date:
        query += " AND date >= %s"
        params.append(from_date)
    if to_date:
        query += " AND date <= %s"
        params.append(to_date)
    if expense_type:
        query += " AND expense_type = %s"
        params.append(expense_type)
    
    query += " ORDER BY date DESC"
    return execute_query(query, tuple(params))


def salary_summary_report(from_date: Optional[date], to_date: Optional[date]) -> List[Dict[str, Any]]:
    # Convert dates to month strings YYYY-MM
    months = []
    if from_date and to_date:
        # Simple logic for month range
        pass
    
    query = """
        SELECT month, COUNT(*) as "employeeCount", SUM(calculated_salary) as "totalSalary", SUM(deductions) as "totalDeductions"
        FROM office_salary_records
        GROUP BY month
        ORDER BY month DESC
    """
    return execute_query(query)


def create_dealer_tracking(payload: Any) -> Dict[str, Any]:
    query = """
    INSERT INTO office_dealer_tracking 
    (dealer_name, area, mobile, opening_order, current_stock, payment_status, retailer_coverage, feedback, next_visit_date, representative_name)
    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
    RETURNING id, dealer_name AS "dealerName", area, mobile, opening_order AS "openingOrder", 
              current_stock AS "currentStock", payment_status AS "paymentStatus", 
              retailer_coverage AS "retailerCoverage", feedback, next_visit_date AS "nextVisitDate", 
              representative_name AS "representativeName", created_at
    """
    rows = execute_query(query, (
        payload.dealerName, payload.area, payload.mobile, payload.openingOrder, 
        payload.currentStock, payload.paymentStatus, payload.retailerCoverage, 
        payload.feedback, payload.nextVisitDate, payload.representativeName
    ))
    return rows[0] if rows else {}


def list_dealer_tracking(search: Optional[str] = None) -> List[Dict[str, Any]]:
    query = """
    SELECT id, dealer_name AS "dealerName", area, mobile, opening_order AS "openingOrder", 
           current_stock AS "currentStock", payment_status AS "paymentStatus", 
           retailer_coverage AS "retailerCoverage", feedback, next_visit_date AS "nextVisitDate", 
           representative_name AS "representativeName", created_at
    FROM office_dealer_tracking
    """
    params = []
    if search:
        query += " WHERE dealer_name ILIKE %s OR area ILIKE %s OR representative_name ILIKE %s"
        search_term = f"%{search}%"
        params.extend([search_term, search_term, search_term])
    
    query += " ORDER BY created_at DESC"
    return execute_query(query, tuple(params) if params else None)


def create_monthly_target(payload: Any) -> Dict[str, Any]:
    query = """
    INSERT INTO office_monthly_targets 
    (month_year, total_dealers_active, total_quintal_sales, total_retailer_connected, collection_status, target_achieved)
    VALUES (%s, %s, %s, %s, %s, %s)
    RETURNING id, month_year AS "monthYear", total_dealers_active AS "totalDealersActive", 
              total_quintal_sales AS "totalQuintalSales", total_retailer_connected AS "totalRetailerConnected", 
              collection_status AS "collectionStatus", target_achieved AS "targetAchieved", created_at
    """
    rows = execute_query(query, (
        payload.monthYear, payload.totalDealersActive, payload.totalQuintalSales, 
        payload.totalRetailerConnected, payload.collectionStatus, payload.targetAchieved
    ))
    return rows[0] if rows else {}


def list_monthly_targets(search: Optional[str] = None) -> List[Dict[str, Any]]:
    query = """
    SELECT id, month_year AS "monthYear", total_dealers_active AS "totalDealersActive", 
           total_quintal_sales AS "totalQuintalSales", total_retailer_connected AS "totalRetailerConnected", 
           collection_status AS "collectionStatus", target_achieved AS "targetAchieved", created_at
    FROM office_monthly_targets
    """
    params = []
    if search:
        query += " WHERE month_year ILIKE %s OR collection_status ILIKE %s OR target_achieved ILIKE %s"
        search_term = f"%{search}%"
        params.extend([search_term, search_term, search_term])

    query += " ORDER BY month_year DESC, created_at DESC"
    return execute_query(query, tuple(params) if params else None)


def create_daily_sales_report(payload: Any) -> Dict[str, Any]:
    # 1. Create the main report entry
    query_report = """
    INSERT INTO office_daily_sales_reports (report_date, total_sales, representative_name)
    VALUES (%s, %s, %s)
    RETURNING id, report_date AS "reportDate", total_sales AS "totalSales", representative_name AS "representativeName", created_at
    """
    report_rows = execute_query(query_report, (payload.reportDate, payload.totalSales, payload.representativeName))
    if not report_rows:
        return {}
    
    report = report_rows[0]
    report_id = report['id']
    
    # 2. Insert line items
    query_item = """
    INSERT INTO office_daily_sales_items (report_id, dealer_name, order_qty, retailer_covered, payment, remark)
    VALUES (%s, %s, %s, %s, %s, %s)
    """
    for item in payload.items:
        execute_query(query_item, (
            report_id, item.dealerName, item.orderQty, item.retailerCovered, item.payment, item.remark
        ))
    
    # Return the full report with items
    report['items'] = [item.dict() for item in payload.items]
    return report


def list_daily_sales_reports(search: Optional[str] = None) -> List[Dict[str, Any]]:
    query = """
    SELECT id, report_date AS "reportDate", total_sales AS "totalSales", 
           representative_name AS "representativeName", created_at
    FROM office_daily_sales_reports
    """
    params = []
    if search:
        query += " WHERE representative_name ILIKE %s OR report_date::text ILIKE %s"
        search_term = f"%{search}%"
        params.extend([search_term, search_term])
        
    query += " ORDER BY report_date DESC, created_at DESC"
    reports = execute_query(query, tuple(params) if params else None)
    
    # Enrich with items
    for report in reports:
        items_query = """
        SELECT dealer_name AS "dealerName", order_qty AS "orderQty", 
               retailer_covered AS "retailerCovered", payment, remark
        FROM office_daily_sales_items
        WHERE report_id = %s
        """
        report['items'] = execute_query(items_query, (report['id'],))
        
    return reports
