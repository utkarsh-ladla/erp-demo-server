"""
Login Activity CRUD Operations
Tracks and manages login attempts for security auditing
"""

from typing import Optional, Dict, Any, List
from app.core.database import execute_query

def log_login_attempt(
    user_id: Optional[str],
    identifier: str,
    status: str,
    ip_address: Optional[str] = None,
    user_agent: Optional[str] = None,
    failure_reason: Optional[str] = None
) -> bool:
    """
    Log a login attempt (success or failure)
    
    Args:
        user_id: User UUID (None if user not found)
        identifier: Email/mobile/username used for login
        status: 'success', 'failed', or 'locked'
        ip_address: Client IP address
        user_agent: Client user agent
        failure_reason: Reason for failure (e.g., 'invalid_password', 'account_locked')
        
    Returns:
        True if logged successfully
    """
    query = """
    INSERT INTO login_activity (user_id, identifier, status, ip_address, user_agent, failure_reason)
    VALUES (%s, %s, %s, %s, %s, %s)
    """
    
    execute_query(query, (user_id, identifier, status, ip_address, user_agent, failure_reason))
    return True

def get_user_login_history(user_id: str, limit: int = 20) -> List[Dict[str, Any]]:
    """
    Get login history for a user
    
    Args:
        user_id: User UUID
        limit: Maximum number of records to return
        
    Returns:
        List of login activity records
    """
    query = """
    SELECT id, identifier, status, ip_address, user_agent, failure_reason, created_at
    FROM login_activity
    WHERE user_id = %s
    ORDER BY created_at DESC
    LIMIT %s
    """
    
    result = execute_query(query, (user_id, limit))
    return result if result else []

def get_failed_login_attempts(identifier: str, minutes: int = 15) -> int:
    """
    Get count of failed login attempts for an identifier in recent time window
    Used for brute force detection
    
    Args:
        identifier: Email/mobile/username
        minutes: Time window in minutes
        
    Returns:
        Count of failed attempts
    """
    query = """
    SELECT COUNT(*) as count
    FROM login_activity
    WHERE identifier = %s
    AND status = 'failed'
    AND created_at > NOW() - INTERVAL '%s minutes'
    """
    
    result = execute_query(query, (identifier, minutes))
    
    if result:
        return result[0]['count']
    
    return 0

def get_recent_login_activity(limit: int = 100) -> List[Dict[str, Any]]:
    """
    Get recent login activity across all users (Admin only)
    
    Args:
        limit: Maximum number of records
        
    Returns:
        List of login activity records with user info
    """
    query = """
    SELECT la.id, la.identifier, la.status, la.ip_address, la.user_agent, 
           la.failure_reason, la.created_at,
           u.name as user_name, u.email as user_email, u.role as role_name
    FROM login_activity la
    LEFT JOIN users u ON u.id = la.user_id
    ORDER BY la.created_at DESC
    LIMIT %s
    """
    
    result = execute_query(query, (limit,))
    return result if result else []

def cleanup_old_login_activity(days: int = 90) -> bool:
    """
    Delete login activity older than specified days
    
    Args:
        days: Age threshold in days
        
    Returns:
        True if cleanup completed
    """
    query = """
    DELETE FROM login_activity
    WHERE created_at < NOW() - INTERVAL '%s days'
    """
    
    execute_query(query, (days,))
    return True
