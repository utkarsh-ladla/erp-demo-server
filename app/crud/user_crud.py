from app.core.database import execute_query
from app.schemas.user_schema import UserCreate
from app.core.security import get_password_hash
from typing import Optional, Dict, Any, List

def get_user_by_email(email: str) -> Optional[Dict[str, Any]]:
    """Get user by email"""
    query = "SELECT * FROM users WHERE email = %s"
    result = execute_query(query, (email,))
    return result[0] if result else None

def get_user_by_identifier(identifier: str) -> Optional[Dict[str, Any]]:
    """
    Get user by email, mobile, or username
    Supports flexible login with any identifier
    """
    query = """
    SELECT * FROM users
    WHERE email = %s OR mobile = %s OR username = %s
    LIMIT 1
    """
    result = execute_query(query, (identifier, identifier, identifier))
    return result[0] if result else None

def get_user_with_role(user_id: str) -> Optional[Dict[str, Any]]:
    """Get user with role information"""
    query = "SELECT * FROM users WHERE id = %s"
    result = execute_query(query, (user_id,))
    return result[0] if result else None

def create_user(user: UserCreate) -> Optional[Dict[str, Any]]:
    """Create a new user"""
    hashed_password = get_password_hash(user.password)
    
    query = """
    INSERT INTO users (name, email, mobile, username, hashed_password, role, is_active, created_at, dealer_code)
    VALUES (%s, %s, %s, %s, %s, %s, TRUE, NOW(), %s)
    RETURNING id, name, email, mobile, username, role, is_active, created_at, dealer_code
    """
    
    result = execute_query(query, (
        user.name,
        user.email,
        user.mobile,
        user.username,
        hashed_password,
        user.role or 'salesman',  # Default to salesman if no role provided
        user.dealer_code
    ))
    
    return result[0] if result else None

def update_last_login(user_id: str) -> bool:
    """Update user's last login timestamp"""
    query = """
    UPDATE users
    SET last_login = NOW(), failed_login_attempts = 0, locked_until = NULL
    WHERE id = %s
    """
    execute_query(query, (user_id,))
    return True

def increment_failed_login(user_id: str) -> int:
    """
    Increment failed login attempts and lock account if threshold exceeded
    Returns current failed attempt count
    """
    from app.core import config
    
    # Increment failed attempts
    query = """
    UPDATE users
    SET failed_login_attempts = failed_login_attempts + 1
    WHERE id = %s
    RETURNING failed_login_attempts
    """
    result = execute_query(query, (user_id,))
    
    if not result:
        return 0
    
    failed_attempts = result[0]['failed_login_attempts']
    
    # Lock account if max attempts exceeded
    if failed_attempts >= config.MAX_LOGIN_ATTEMPTS:
        from datetime import datetime, timedelta, timezone
        locked_until = datetime.now(timezone.utc) + timedelta(minutes=config.LOCKOUT_DURATION_MINUTES)
        
        lock_query = """
        UPDATE users
        SET locked_until = %s
        WHERE id = %s
        """
        execute_query(lock_query, (locked_until, user_id))
    
    return failed_attempts

def is_account_locked(user: Dict[str, Any]) -> bool:
    """Check if user account is currently locked"""
    if not user.get('locked_until'):
        return False
    
    from datetime import datetime, timezone
    locked_until = user['locked_until']
    
    # Handle both datetime objects and strings
    if isinstance(locked_until, str):
        from dateutil import parser
        locked_until = parser.parse(locked_until)
    
    return locked_until > datetime.now(timezone.utc)

def update_user_password(user_id: str, new_password: str) -> bool:
    """Update user password (for password reset)"""
    hashed_password = get_password_hash(new_password)
    query = """
    UPDATE users
    SET hashed_password = %s, failed_login_attempts = 0, locked_until = NULL
    WHERE id = %s
    RETURNING id
    """
    result = execute_query(query, (hashed_password, user_id))
    return bool(result)

def update_user(user_id: str, data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """Update user information"""
    if not data:
        return None
        
    set_clauses = []
    params = []
    
    for key, value in data.items():
        set_clauses.append(f"{key} = %s")
        params.append(value)
        
    params.append(user_id)
    
    query = f"""
    UPDATE users 
    SET {', '.join(set_clauses)}, updated_at = NOW() 
    WHERE id = %s 
    RETURNING id, name, email, mobile, username, role, is_active, dealer_code
    """
    
    result = execute_query(query, tuple(params))
    return result[0] if result else None
def get_all_users(page: int = 1, limit: int = 50, role: Optional[str] = None) -> Dict[str, Any]:
    """List all users with pagination and total count"""
    offset = (page - 1) * limit
    params = []
    
    # Base queries
    count_query = "SELECT COUNT(*) as total FROM users"
    data_query = """
    SELECT id, name, email, mobile, username, role, is_active, dealer_code, created_at, last_login 
    FROM users 
    """
    
    # Add role filter if provided
    if role:
        count_query += " WHERE role = %s"
        data_query += " WHERE role = %s"
        params.append(role)
        
    # Get total count
    count_result = execute_query(count_query, tuple(params) if params else None)
    total = count_result[0]['total'] if count_result else 0
    
    # Add ordering and pagination to data query
    data_query += " ORDER BY created_at DESC LIMIT %s OFFSET %s"
    params.extend([limit, offset])
    
    # Get paginated data
    users = execute_query(data_query, tuple(params))
    
    return {
        "data": users,
        "total": total,
        "page": page,
        "limit": limit
    }

def delete_user(user_id: str) -> bool:
    """Soft delete a user by deactivating their account"""
    query = "UPDATE users SET is_active = FALSE, updated_at = NOW() WHERE id = %s"
    execute_query(query, (user_id,))
    return True
