from datetime import datetime, timedelta, timezone
from typing import Optional, Dict, Any
from jose import jwt, JWTError
from passlib.context import CryptContext
from app.core import config
from app.core.database import execute_query
import hashlib

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

def verify_password(plain_password: str, hashed_password: str) -> bool:
    return pwd_context.verify(plain_password, hashed_password)

def get_password_hash(password: str) -> str:
    return pwd_context.hash(password)

def hash_token(token: str) -> str:
    """Create SHA256 hash of JWT token for session tracking"""
    return hashlib.sha256(token.encode()).hexdigest()

def create_access_token(
    data: dict, 
    expires_delta: Optional[timedelta] = None,
    session_id: Optional[str] = None
) -> str:
    """
    Create JWT access token with role and session information
    
    Args:
        data: Token payload (should include 'sub', 'role_id')
        expires_delta: Token expiration time
        session_id: Session UUID for tracking
    """
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.now(timezone.utc) + expires_delta
    else:
        expire = datetime.now(timezone.utc) + timedelta(minutes=15)
    
    to_encode.update({
        "exp": expire,
        "iat": datetime.now(timezone.utc)
    })
    
    if session_id:
        to_encode["session_id"] = str(session_id)
    
    encoded_jwt = jwt.encode(to_encode, config.SECRET_KEY, algorithm=config.ALGORITHM)
    return encoded_jwt

def decode_token(token: str) -> Optional[Dict[str, Any]]:
    """
    Decode and verify JWT token
    
    Returns:
        Decoded payload or None if invalid
    """
    try:
        payload = jwt.decode(token, config.SECRET_KEY, algorithms=[config.ALGORITHM])
        return payload
    except JWTError:
        return None

def create_session(
    user_id: str,
    token: str,
    ip_address: Optional[str] = None,
    user_agent: Optional[str] = None
) -> Optional[Dict[str, Any]]:
    """
    Create a new session record in database
    
    Args:
        user_id: User UUID
        token: JWT token (will be hashed)
        ip_address: Client IP address
        user_agent: Client user agent string
        
    Returns:
        Session record with id and expires_at
    """
    token_hash_value = hash_token(token)
    
    # Calculate session expiry
    session_timeout = getattr(config, 'SESSION_TIMEOUT_MINUTES', 30)
    expires_at = datetime.now(timezone.utc) + timedelta(minutes=session_timeout)
    
    query = """
    INSERT INTO sessions (user_id, token_hash, ip_address, user_agent, expires_at)
    VALUES (%s, %s, %s, %s, %s)
    RETURNING id, expires_at
    """
    
    result = execute_query(query, (user_id, token_hash_value, ip_address, user_agent, expires_at))
    
    if result:
        return {
            'id': result[0]['id'],
            'expires_at': result[0]['expires_at']
        }
    
    return None

def verify_session(token: str) -> Optional[Dict[str, Any]]:
    """
    Verify that session is still active
    
    Args:
        token: JWT token
        
    Returns:
        Session info if valid, None otherwise
    """
    token_hash_value = hash_token(token)
    
    query = """
    SELECT s.id, s.user_id, s.expires_at, s.is_active,
           u.email, u.role, u.is_active as user_active
    FROM sessions s
    JOIN users u ON u.id = s.user_id
    WHERE s.token_hash = %s
    AND s.is_active = TRUE
    AND s.expires_at > NOW()
    AND u.is_active = TRUE
    """
    
    result = execute_query(query, (token_hash_value,))
    
    if result:
        return result[0]
    
    return None

def invalidate_session(token: str) -> bool:
    """
    Invalidate a session (logout)
    
    Args:
        token: JWT token
        
    Returns:
        True if session was invalidated
    """
    token_hash_value = hash_token(token)
    
    query = """
    UPDATE sessions
    SET is_active = FALSE, revoked_at = NOW()
    WHERE token_hash = %s
    """
    
    execute_query(query, (token_hash_value,))
    return True

def invalidate_all_user_sessions(user_id: str) -> bool:
    """
    Invalidate all sessions for a user (e.g., after password reset)
    
    Args:
        user_id: User UUID
        
    Returns:
        True if sessions were invalidated
    """
    query = """
    UPDATE sessions
    SET is_active = FALSE, revoked_at = NOW()
    WHERE user_id = %s AND is_active = TRUE
    """
    
    execute_query(query, (user_id,))
    return True

def cleanup_expired_sessions():
    """Delete expired sessions (background task)"""
    query = """
    DELETE FROM sessions
    WHERE expires_at < NOW() OR (is_active = FALSE AND revoked_at < NOW() - INTERVAL '7 days')
    """
    execute_query(query)

