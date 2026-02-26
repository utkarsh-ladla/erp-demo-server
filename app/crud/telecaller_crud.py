from typing import List, Dict, Any, Optional
from uuid import UUID
from datetime import date, datetime
import pytz
from app.core.database import execute_query
from app.schemas.telecaller_schema import CallCreate, LeadType

def get_assigned_leads(
    telecaller_id: Optional[UUID] = None,
    search: Optional[str] = None,
    status: Optional[str] = None
) -> List[Dict[str, Any]]:

    query = """
    WITH LatestCalls AS (
        SELECT DISTINCT ON (lead_id)
            lead_id,
            status,
            created_at
        FROM telecaller_calls
        ORDER BY lead_id, created_at DESC
    ),
    NextFollowups AS (
        SELECT DISTINCT ON (lead_id)
            lead_id,
            followup_date,
            followup_time,
            reason,
            is_completed
        FROM telecaller_followups
        WHERE is_completed = FALSE
        ORDER BY lead_id, followup_date ASC
    )

    SELECT 
        a.id AS allocation_id,
        a.lead_id AS id,
        a.lead_id,
        a.lead_type,
        a.allocated_at,

        -- Telecaller details
        t.id AS telecaller_id,
        t.name AS telecaller_name,
        t.mobile AS telecaller_mobile,

        -- Salesman details (Dealer only)
        CASE 
            WHEN a.lead_type = 'dealer' THEN s.id
            ELSE NULL
        END AS salesman_id,

        CASE 
            WHEN a.lead_type = 'dealer' THEN s.name
            ELSE NULL
        END AS salesman_name,

        -- Lead Details
        CASE 
            WHEN a.lead_type = 'dealer' THEN d.business_name
            WHEN a.lead_type = 'customer' THEN c.name
        END AS name,

        CASE 
            WHEN a.lead_type = 'dealer' THEN d.area
            WHEN a.lead_type = 'customer' THEN c.area
        END AS area,

        CASE 
            WHEN a.lead_type = 'dealer' THEN d.mobile
            WHEN a.lead_type = 'customer' THEN c.mobile
        END AS contact,

        -- Last Call
        lc.status AS last_status,
        lc.created_at AS last_call_at,

        -- Next Followup
        nf.followup_date,
        nf.followup_time,
        nf.reason AS followup_reason,

        -- Outstanding Calculation
        CASE
            WHEN a.lead_type = 'customer' THEN COALESCE(c.outstanding_amount, 0)

            WHEN a.lead_type = 'dealer' THEN (
                COALESCE((
                    SELECT SUM(total_amount)
                    FROM dealer_orders
                    WHERE dealer_code = d.dealer_code
                    AND status IN ('Approved', 'Dispatched', 'Delivered')
                ), 0)
                -
                COALESCE((
                    SELECT SUM(amount)
                    FROM dealer_payment_entries
                    WHERE dealer_code = d.dealer_code
                    AND status = 'Approved'
                ), 0)
            )

            ELSE 0
        END AS outstanding_amount

    FROM telecaller_allocations a

    -- Join telecaller details
    JOIN users t ON t.id = a.telecaller_id

    -- Dealer join
    LEFT JOIN dealers d 
        ON a.lead_type = 'dealer'
        AND a.lead_id = d.id

    -- Salesman join (for dealers)
    LEFT JOIN users s
        ON a.lead_type = 'dealer'
        AND d.salesman_id = s.id

    -- Customer join
    LEFT JOIN customers c 
        ON a.lead_type = 'customer'
        AND a.lead_id = c.id

    -- Latest call
    LEFT JOIN LatestCalls lc 
        ON lc.lead_id = a.lead_id

    -- Followups
    LEFT JOIN NextFollowups nf 
        ON nf.lead_id = a.lead_id

    WHERE a.is_active = TRUE
    """

    params = []
    
    # 👤 Filter by Telecaller (if provided)
    if telecaller_id:
        query += " AND a.telecaller_id = %s"
        params.append(str(telecaller_id))

    # 🔍 Search Filter
    if search:
        query += """
        AND (
            (CASE 
                WHEN a.lead_type = 'dealer' THEN d.business_name
                WHEN a.lead_type = 'customer' THEN c.name
            END) ILIKE %s
            OR
            (CASE 
                WHEN a.lead_type = 'dealer' THEN d.mobile
                WHEN a.lead_type = 'customer' THEN c.mobile
            END) ILIKE %s
        )
        """
        params.extend([f"%{search}%", f"%{search}%"])

    # 📌 Status Filter
    if status:
        if status == "New":
            query += " AND lc.status IS NULL"
        else:
            query += " AND lc.status = %s"
            params.append(status)

    query += " ORDER BY lc.created_at DESC NULLS LAST"

    return execute_query(query, tuple(params))


def log_call(telecaller_id: UUID, payload: CallCreate) -> Dict[str, Any]:
    """
    Log a call interaction and optionally schedule a follow-up.
    """
    # 1. Insert into telecaller_calls
    call_query = """
    INSERT INTO telecaller_calls (telecaller_id, lead_id, lead_type, status, remarks)
    VALUES (%s, %s, %s, %s, %s)
    RETURNING id, created_at
    """
    call_results = execute_query(
        call_query, 
        (str(telecaller_id), str(payload.lead_id), payload.lead_type.value, payload.status.value, payload.remarks)
    )
    
    # 1.5 Auto-activate dealer lead if marked as Interested or Order Confirmed
    if payload.lead_type.value == 'dealer' and payload.status.value in ['Interested', 'Order Confirmed']:
        activate_query = "UPDATE dealers SET is_active = TRUE WHERE id = %s"
        execute_query(activate_query, (str(payload.lead_id),))
    
    # 2. Schedule follow-up if date is provided
    if payload.followup_date:
        followup_query = """
        INSERT INTO telecaller_followups (telecaller_id, lead_id, lead_type, followup_date, followup_time, reason, is_completed)
        VALUES (%s, %s, %s, %s, %s, %s, FALSE)
        """
        execute_query(
            followup_query,
            (str(telecaller_id), str(payload.lead_id), payload.lead_type.value, payload.followup_date, payload.followup_time, payload.remarks)
        )
    
    # 3. Auto-complete existing pending follow-ups for this lead/telecaller
    complete_query = """
    UPDATE telecaller_followups 
    SET is_completed = TRUE, updated_at = CURRENT_TIMESTAMP
    WHERE telecaller_id = %s AND lead_id = %s AND is_completed = FALSE
    """
    execute_query(complete_query, (str(telecaller_id), str(payload.lead_id)))
        
    return call_results[0] if call_results else {}

def get_pending_followups(telecaller_id: Optional[UUID] = None) -> List[Dict[str, Any]]:
    """
    Fetch all pending follow-ups.
    If telecaller_id is provided, filter by it.
    If None, return all (for admins).
    """
    query = """
    SELECT 
        f.id,
        f.lead_id,
        f.lead_type,
        f.telecaller_id,
        t.name AS telecaller_name,
        
        -- Lead Details
        CASE 
            WHEN f.lead_type = 'dealer' THEN d.business_name
            WHEN f.lead_type = 'customer' THEN c.name
        END AS lead_name,

        CASE 
            WHEN f.lead_type = 'dealer' THEN d.area
            WHEN f.lead_type = 'customer' THEN c.area
        END AS area,

        CASE 
            WHEN f.lead_type = 'dealer' THEN d.mobile
            WHEN f.lead_type = 'customer' THEN c.mobile
        END AS contact,

        -- Outstanding Calculation
        CASE
            WHEN f.lead_type = 'customer' THEN COALESCE(c.outstanding_amount, 0)
            WHEN f.lead_type = 'dealer' THEN (
                COALESCE((
                    SELECT SUM(total_amount)
                    FROM dealer_orders
                    WHERE dealer_code = d.dealer_code
                    AND status IN ('Approved', 'Dispatched', 'Delivered')
                ), 0)
                -
                COALESCE((
                    SELECT SUM(amount)
                    FROM dealer_payment_entries
                    WHERE dealer_code = d.dealer_code
                    AND status = 'Approved'
                ), 0)
            )
            ELSE 0
        END AS outstanding_amount,
        
        f.followup_date,
        f.followup_time,
        f.reason,
        f.is_completed

    FROM telecaller_followups f
    
    -- Join Telecaller Info
    LEFT JOIN users t ON f.telecaller_id = t.id
    
    -- Dealer join
    LEFT JOIN dealers d 
        ON f.lead_type = 'dealer'
        AND f.lead_id = d.id

    -- Customer join
    LEFT JOIN customers c 
        ON f.lead_type = 'customer'
        AND f.lead_id = c.id

    WHERE f.is_completed = FALSE
    """
    
    params = []
    if telecaller_id:
        query += " AND f.telecaller_id = %s"
        params.append(str(telecaller_id))
        
    query += " ORDER BY f.followup_date ASC, f.followup_time ASC"

    return execute_query(query, tuple(params))


def create_followup(telecaller_id: UUID, data: Dict[str, Any]) -> Dict[str, Any]:
    query = """
    INSERT INTO telecaller_followups
        (telecaller_id, lead_type, lead_id, followup_date, followup_time, reason)
    VALUES (%s, %s, %s, %s, %s, %s)
    RETURNING id, telecaller_id, lead_type, lead_id, followup_date, followup_time, reason, is_completed
    """
    
    values = (
        str(telecaller_id),
        data["lead_type"],
        str(data["lead_id"]),
        data["followup_date"],
        data.get("followup_time"),
        data.get("reason"),
    )

    result = execute_query(query, values)
    return result[0] if result else {}


def get_call_history(telecaller_id: UUID, lead_id: Optional[UUID] = None) -> List[Dict[str, Any]]:
    """
    Fetch call history for a telecaller, optionally filtered by lead.
    """
    query = """
    SELECT 
        c.id,
        c.lead_id,
        c.lead_type,
        
        -- Lead Details
        CASE 
            WHEN c.lead_type = 'dealer' THEN d.business_name
            WHEN c.lead_type = 'customer' THEN cust.name
        END AS lead_name,

        CASE 
            WHEN c.lead_type = 'dealer' THEN d.mobile
            WHEN c.lead_type = 'customer' THEN cust.mobile
        END AS contact,
        
        CASE 
            WHEN c.lead_type = 'dealer' THEN d.area
            WHEN c.lead_type = 'customer' THEN cust.area
        END AS area,

        c.status,
        c.remarks,
        c.created_at
    FROM telecaller_calls c
    
    -- Dealer join
    LEFT JOIN dealers d 
        ON c.lead_type = 'dealer'
        AND c.lead_id = d.id

    -- Customer join
    LEFT JOIN customers cust 
        ON c.lead_type = 'customer'
        AND c.lead_id = cust.id

    WHERE c.telecaller_id = %s
    """
    params = [str(telecaller_id)]
    if lead_id:
        query += " AND c.lead_id = %s"
        params.append(str(lead_id))
        
    query += " ORDER BY c.created_at DESC"
    return execute_query(query, tuple(params))

def get_daily_activity_stats(telecaller_id: UUID) -> Dict[str, Any]:
    """
    Get statistics for today's activity in IST.
    """
    # Get today's date in IST (Asia/Kolkata)
    ist = pytz.timezone('Asia/Kolkata')
    today = datetime.now(ist).date()
    
    # Total calls today (IST)
    calls_query = """
        SELECT COUNT(*) as count FROM telecaller_calls 
        WHERE telecaller_id = %s 
        AND (created_at AT TIME ZONE 'UTC' AT TIME ZONE 'Asia/Kolkata')::date = %s
    """
    total_calls = execute_query(calls_query, (str(telecaller_id), today))[0]['count']
    
    # Interested leads today (IST)
    interested_query = """
        SELECT COUNT(*) as count FROM telecaller_calls 
        WHERE telecaller_id = %s 
        AND (created_at AT TIME ZONE 'UTC' AT TIME ZONE 'Asia/Kolkata')::date = %s 
        AND status = 'Interested'
    """
    interested_count = execute_query(interested_query, (str(telecaller_id), today))[0]['count']
    
    # Follow-ups scheduled today (IST)
    scheduled_query = """
        SELECT COUNT(*) as count FROM telecaller_followups 
        WHERE telecaller_id = %s 
        AND (created_at AT TIME ZONE 'UTC' AT TIME ZONE 'Asia/Kolkata')::date = %s
    """
    followups_scheduled = execute_query(scheduled_query, (str(telecaller_id), today))[0]['count']
    
    # Follow-ups completed today (IST)
    completed_query = """
        SELECT COUNT(*) as count FROM telecaller_followups 
        WHERE telecaller_id = %s 
        AND (updated_at AT TIME ZONE 'UTC' AT TIME ZONE 'Asia/Kolkata')::date = %s 
        AND is_completed = TRUE
    """
    followups_completed = execute_query(completed_query, (str(telecaller_id), today))[0]['count']
    
    return {
        "total_calls": total_calls,
        "interested_count": interested_count,
        "followups_scheduled": followups_scheduled,
        "followups_completed": followups_completed
    }

def mark_followup_complete(telecaller_id: UUID, followup_id: UUID) -> bool:
    """
    Mark a follow-up as completed.
    """
    query = "UPDATE telecaller_followups SET is_completed = TRUE, updated_at = CURRENT_TIMESTAMP WHERE id = %s AND telecaller_id = %s"
    execute_query(query, (str(followup_id), str(telecaller_id)))
    return True


def allocate_lead(telecaller_id: UUID, lead_id: UUID, lead_type: str) -> bool:
    """
    Assign a lead to a telecaller.
    """
    query = """
    INSERT INTO telecaller_allocations (telecaller_id, lead_id, lead_type, is_active)
    VALUES (%s, %s, %s, TRUE)
    ON CONFLICT (telecaller_id, lead_type, lead_id) DO UPDATE SET is_active = TRUE
    RETURNING id
    """
    result = execute_query(query, (str(telecaller_id), str(lead_id), lead_type))
    return bool(result)


def create_telecaller_dealer_lead(payload: Any) -> Optional[Dict[str, Any]]:
    """
    Create a new dealer lead for telecaller.
    is_active is set to FALSE by default for telecaller leads.
    """
    # Generate Dealer Code
    try:
        seq = execute_query("SELECT nextval('dealer_code_seq')")
        code = f"DLR-{seq[0]['nextval']:05d}"
    except Exception:
        code = f"DLR-{datetime.now().strftime('%Y%m%d%H%M%S')}"

    query = """
    INSERT INTO dealers (
        dealer_code, business_name, owner_name, mobile, email, address, area, 
        credit_limit, salesman_id, telecaller_id, is_active
    )
    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, FALSE)
    RETURNING id, dealer_code, business_name, owner_name, mobile, email, address, area, credit_limit, is_active
    """
    
    params = (
        code,
        payload.name,
        payload.contact_person or payload.name,
        payload.mobile,
        payload.email,
        payload.address,
        payload.area,
        payload.credit_limit or 0,
        str(payload.salesman_id) if payload.salesman_id else None,
        str(payload.telecaller_id) if payload.telecaller_id else None
    )
    
    result = execute_query(query, params)
    if result:
        return {"dealer": result[0]}
    return None


def create_telecaller_customer_lead(payload: Any) -> Optional[Dict[str, Any]]:
    """
    Create a new customer lead for telecaller.
    is_active is set to TRUE by default.
    """
    # 1. Generate sequential customer ID
    id_query = "SELECT MAX(customer_id) as max_id FROM customers WHERE customer_id LIKE 'CUST%'"
    id_result = execute_query(id_query)
    
    if not id_result or not id_result[0]['max_id']:
        customer_id = "CUST001"
    else:
        try:
            current_max = id_result[0]['max_id']
            num_part = int(current_max.replace("CUST", ""))
            customer_id = f"CUST{num_part + 1:03d}"
        except Exception:
            customer_id = f"CUST{datetime.now().strftime('%Y%m%d%H%M')}"
    
    # 2. Insert Customer
    insert_query = """
    INSERT INTO customers (
        customer_id, name, area, route, contact_person, mobile, email, 
        address, credit_limit, is_active
    )
    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, TRUE)
    RETURNING *, 'shopkeeper' as customer_type
    """
    
    params = (
        customer_id,
        payload.name,
        payload.area,
        payload.route or 'N/A',
        payload.contact_person,
        payload.mobile,
        payload.email,
        payload.address,
        float(payload.credit_limit) if payload.credit_limit else 0
    )
    
    result = execute_query(insert_query, params)
    return result[0] if result else None


def reallocate_lead(lead_id: UUID, lead_type: str, new_telecaller_id: UUID) -> bool:
    """
    Re-assign a lead to a different telecaller.
    1. Deactivate existing active allocations for this lead.
    2. Create a new allocation for the new telecaller.
    3. If Dealer, update dealers table telecaller_id.
    """
    # 1. Deactivate old allocations
    deactivate_query = """
    UPDATE telecaller_allocations
    SET is_active = FALSE
    WHERE lead_id = %s AND lead_type = %s AND is_active = TRUE
    """
    execute_query(deactivate_query, (str(lead_id), lead_type))

    # 2. Update Dealer table if lead_type is dealer
    if lead_type == 'dealer':
        update_dealer_query = """
        UPDATE dealers
        SET telecaller_id = %s
        WHERE id = %s
        """
        execute_query(update_dealer_query, (str(new_telecaller_id), str(lead_id)))

    # 3. Create new allocation
    return allocate_lead(new_telecaller_id, lead_id, lead_type)
