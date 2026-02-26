"""
OTP Service for Password Reset
Handles OTP generation, delivery, and verification
"""

import random
import hashlib
from datetime import datetime, timedelta, timezone
from typing import Optional, Dict, Any
from app.core.database import execute_query
from app.core import config

class OTPService:
    """Service for managing OTP tokens"""
    
    @staticmethod
    def generate_otp(length: int = 6) -> str:
        """Generate a random numeric OTP"""
        return ''.join([str(random.randint(0, 9)) for _ in range(length)])
    
    @staticmethod
    def hash_token(token: str) -> str:
        """Hash OTP token for secure storage"""
        return hashlib.sha256(token.encode()).hexdigest()
    
    @staticmethod
    def create_reset_token(user_id: str, delivery_method: str = 'email') -> Dict[str, Any]:
        """
        Create a password reset token for a user
        
        Args:
            user_id: UUID of the user
            delivery_method: 'email' or 'sms'
            
        Returns:
            dict with 'token' (plain OTP) and 'expires_at'
        """
        # Generate OTP
        otp = OTPService.generate_otp()
        token_hash = OTPService.hash_token(otp)
        
        # Set expiry (default 10 minutes)
        expiry_minutes = getattr(config, 'OTP_EXPIRY_MINUTES', 10)
        expires_at = datetime.now(timezone.utc) + timedelta(minutes=expiry_minutes)
        
        # Invalidate any existing tokens for this user
        invalidate_query = """
        UPDATE password_reset_tokens 
        SET is_verified = TRUE 
        WHERE user_id = %s AND is_verified = FALSE
        """
        execute_query(invalidate_query, (user_id,))
        
        # Insert new token
        insert_query = """
        INSERT INTO password_reset_tokens (user_id, token, token_hash, delivery_method, expires_at)
        VALUES (%s, %s, %s, %s, %s)
        RETURNING id, expires_at
        """
        
        result = execute_query(insert_query, (user_id, otp, token_hash, delivery_method, expires_at))
        
        if result:
            return {
                'token': otp,  # Return plain OTP for sending
                'expires_at': result[0]['expires_at'],
                'delivery_method': delivery_method
            }
        
        return None
    
    @staticmethod
    def verify_token(identifier: str, token: str) -> Optional[Dict[str, Any]]:
        """
        Verify OTP token and return user info if valid
        
        Args:
            identifier: Email or mobile number
            token: Plain OTP token
            
        Returns:
            User dict if valid, None otherwise
        """
        token_hash = OTPService.hash_token(token)
        
        # Find valid token
        query = """
        SELECT prt.id, prt.user_id, prt.expires_at, prt.is_verified,
               u.email, u.mobile, u.name
        FROM password_reset_tokens prt
        JOIN users u ON u.id = prt.user_id
        WHERE prt.token_hash = %s
        AND (u.email = %s OR u.mobile = %s)
        AND prt.is_verified = FALSE
        AND prt.expires_at > NOW()
        ORDER BY prt.created_at DESC
        LIMIT 1
        """
        
        result = execute_query(query, (token_hash, identifier, identifier))
        
        if not result:
            return None
        
        token_record = result[0]
        
        # Mark token as verified
        update_query = """
        UPDATE password_reset_tokens
        SET is_verified = TRUE, verified_at = NOW()
        WHERE id = %s
        """
        execute_query(update_query, (token_record['id'],))
        
        return {
            'user_id': token_record['user_id'],
            'email': token_record['email'],
            'name': token_record['name']
        }
    
    @staticmethod
    def send_otp_email(email: str, otp: str, user_name: str = None) -> bool:
        """
        Send OTP via email
        
        Args:
            email: Recipient email
            otp: OTP token
            user_name: User's name for personalization
            
        Returns:
            True if sent successfully
        """
        # TODO: Implement actual email sending using SMTP
        # For now, just print to console (development mode)
        print(f"\n{'='*50}")
        print(f"📧 PASSWORD RESET OTP")
        print(f"{'='*50}")
        print(f"To: {email}")
        if user_name:
            print(f"Name: {user_name}")
        print(f"OTP: {otp}")
        print(f"Valid for: {getattr(config, 'OTP_EXPIRY_MINUTES', 10)} minutes")
        print(f"{'='*50}\n")
        
        # In production, use SMTP:
        # import smtplib
        # from email.mime.text import MIMEText
        # ...
        
        return True
    
    @staticmethod
    def send_otp_sms(mobile: str, otp: str) -> bool:
        """
        Send OTP via SMS
        
        Args:
            mobile: Recipient mobile number
            otp: OTP token
            
        Returns:
            True if sent successfully
        """
        # TODO: Implement SMS gateway integration (Twilio, AWS SNS, etc.)
        # For now, just print to console (development mode)
        print(f"\n{'='*50}")
        print(f"📱 PASSWORD RESET OTP (SMS)")
        print(f"{'='*50}")
        print(f"To: {mobile}")
        print(f"Message: Your DSBMS password reset OTP is: {otp}")
        print(f"Valid for: {getattr(config, 'OTP_EXPIRY_MINUTES', 10)} minutes")
        print(f"{'='*50}\n")
        
        # In production, use SMS gateway:
        # from twilio.rest import Client
        # client = Client(account_sid, auth_token)
        # message = client.messages.create(...)
        
        return True
    
    @staticmethod
    def cleanup_expired_tokens():
        """Delete expired OTP tokens (background task)"""
        query = """
        DELETE FROM password_reset_tokens
        WHERE expires_at < NOW() OR is_verified = TRUE
        """
        execute_query(query)
