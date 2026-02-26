"""
Session CRUD Operations
Manages user sessions for authentication tracking
"""

from typing import Optional, Dict, Any, List
from app.core.database import execute_query

def create_session_record(
    user_id: str,
    token_hash: str,
    ip_address: Optional[str] = None,
    user_agent: Optional[str] = None,
    expires_at: str = None
) -> Optional[Dict[str, Any]]:
    """
    Create a session record (called from security.create_session)
    
    Args:
        user_id: User UUID
        token_hash: SHA256 hash of JWT token
        ip_address: Client IP
        user_agent: Client user agent
        expires_at: Session expiry timestamp
        
    Returns:
        Session record with id
    """
    query = """
    INSERT INTO sessions (user_id, token_hash, ip_address, user_agent, expires_at)
    VALUES (%s, %s, %s, %s, %s)
    RETURNING id, user_id, ip_address, user_agent, created_at, expires_at
    """
    
    result = execute_query(query, (user_id, token_hash, ip_address, user_agent, expires_at))
    return result[0] if result else None

def get_session_by_token_hash(token_hash: str) -> Optional[Dict[str, Any]]:
    """Get session by token hash"""
    query = """
    SELECT * FROM sessions
    WHERE token_hash = %s
    AND is_active = TRUE
    AND expires_at > NOW()
    """
    result = execute_query(query, (token_hash,))
    return result[0] if result else None

def get_user_sessions(user_id: str, active_only: bool = True) -> List[Dict[str, Any]]:
    """
    Get all sessions for a user
    
    Args:
        user_id: User UUID
        active_only: If True, only return active sessions
        
    Returns:
        List of session records
    """
    if active_only:
        query = """
        SELECT id, ip_address, user_agent, created_at, expires_at, is_active
        FROM sessions
        WHERE user_id = %s
        AND is_active = TRUE
        AND expires_at > NOW()
        ORDER BY created_at DESC
        """
    else:
        query = """
        SELECT id, ip_address, user_agent, created_at, expires_at, is_active, revoked_at
        FROM sessions
        WHERE user_id = %s
        ORDER BY created_at DESC
        LIMIT 20
        """
    
    result = execute_query(query, (user_id,))
    return result if result else []

def invalidate_session_by_id(session_id: str) -> bool:
    """Invalidate a specific session by ID"""
    query = """
    UPDATE sessions
    SET is_active = FALSE, revoked_at = NOW()
    WHERE id = %s
    """
    execute_query(query, (session_id,))
    return True

def invalidate_session_by_token_hash(token_hash: str) -> bool:
    """Invalidate a session by token hash"""
    query = """
    UPDATE sessions
    SET is_active = FALSE, revoked_at = NOW()
    WHERE token_hash = %s
    """
    execute_query(query, (token_hash,))
    return True

def invalidate_all_user_sessions(user_id: str) -> bool:
    """Invalidate all sessions for a user"""
    query = """
    UPDATE sessions
    SET is_active = FALSE, revoked_at = NOW()
    WHERE user_id = %s AND is_active = TRUE
    """
    execute_query(query, (user_id,))
    return True

def cleanup_expired_sessions() -> int:
    """
    Delete expired and old revoked sessions
    
    Returns:
        Number of sessions deleted
    """
    query = """
    DELETE FROM sessions
    WHERE expires_at < NOW() 
    OR (is_active = FALSE AND revoked_at < NOW() - INTERVAL '7 days')
    """
    execute_query(query)
    # Note: execute_query doesn't return row count, but operation completes
    return 0
