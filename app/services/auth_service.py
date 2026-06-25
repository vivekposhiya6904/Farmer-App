# app/services/auth_service.py
import logging
from typing import Dict, Any, Optional, Tuple
from datetime import datetime
from bson import ObjectId
from app.models.user_model import UserModel
from app.utils.security import security
from app.database.mongodb import get_db
from pymongo.errors import DuplicateKeyError
from app.config.settings import settings

logger = logging.getLogger(__name__)

class AuthService:
    """Authentication service for user management"""
    
    def __init__(self):
        self.user_model = None
        self._initialize()
    
    def _initialize(self):
        """Initialize user model lazily when database is ready"""
        try:
            db = get_db()
            self.user_model = UserModel(db)
        except Exception as e:
            logger.warning(f"AuthService waiting for database connection: {e}")
            self.user_model = None
    
    def _ensure_model(self):
        """Ensure user model is initialized"""
        if self.user_model is None:
            self._initialize()
            if self.user_model is None:
                raise Exception("Database not available. Please try again later.")
    
    def register_user(self, user_data: Dict[str, Any]) -> Tuple[bool, Optional[Dict[str, Any]], Optional[str]]:
        """
        Register a new user and generate JWT tokens
        Returns: (success, auth_data, error_message)
        """
        self._ensure_model()
        
        try:
            # Validate email format
            if not security.validate_email(user_data["email"]):
                return False, None, "Invalid email format"
            
            # Validate mobile format
            if not security.validate_mobile(user_data["mobile"]):
                return False, None, "Invalid mobile number. Must be 10 digits starting with 6-9"
            
            # Validate password strength
            is_valid, password_error = security.validate_password_strength(user_data["password"])
            if not is_valid:
                return False, None, password_error
            
            # Check if passwords match
            if user_data["password"] != user_data["confirm_password"]:
                return False, None, "Passwords do not match"
            
            # Check if email already exists
            existing_user = self.user_model.find_by_email(user_data["email"])
            if existing_user:
                return False, None, "Email already registered"
            
            # Check if mobile already exists
            existing_user = self.user_model.find_by_mobile(user_data["mobile"])
            if existing_user:
                return False, None, "Mobile number already registered"
            
            # Hash password
            hashed_password = security.hash_password(user_data["password"])
            
            # Create user document
            user_doc = {
                "full_name": user_data["full_name"].strip(),
                "email": user_data["email"].lower().strip(),
                "mobile": user_data["mobile"].strip(),
                "password_hash": hashed_password,
                "is_active": True,
                "created_at": datetime.utcnow(),
                "updated_at": datetime.utcnow()
            }
            
            # Insert user
            user_id = self.user_model.create_user(user_doc)
            
            # Generate JWT Access and Refresh tokens
            token_data = {"sub": user_id, "email": user_doc["email"]}
            access_token = security.create_access_token(token_data)
            refresh_token = security.create_refresh_token(token_data)
            
            auth_data = {
                "access_token": access_token,
                "refresh_token": refresh_token,
                "token_type": "bearer",
                "expires_in": settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
                "user": {
                    "id": user_id,
                    "full_name": user_doc["full_name"],
                    "email": user_doc["email"],
                    "mobile": user_doc["mobile"],
                    "is_active": user_doc["is_active"]
                }
            }
            
            return True, auth_data, None
            
        except DuplicateKeyError as e:
            logger.error(f"Duplicate key error: {e}")
            return False, None, "User already exists with this email or mobile"
        except Exception as e:
            logger.error(f"Registration error: {e}")
            return False, None, "Registration failed. Please try again"
    
    def login_user(self, email: str, password: str) -> Tuple[bool, Optional[Dict[str, Any]], Optional[str]]:
        """
        Authenticate user and return tokens
        Returns: (success, tokens, error_message)
        """
        self._ensure_model()
        
        try:
            # Find user by email
            user = self.user_model.find_by_email(email.lower().strip())
            if not user:
                return False, None, "Invalid email or password"
            
            # Check if user is active
            if not user.get("is_active", False):
                return False, None, "Account is deactivated. Please contact support"
            
            # Verify password
            if not security.verify_password(password, user["password_hash"]):
                return False, None, "Invalid email or password"
            
            # Update last login
            self.user_model.update_last_login(user["_id"])
            
            # Create tokens
            token_data = {"sub": user["_id"], "email": user["email"]}
            access_token = security.create_access_token(token_data)
            refresh_token = security.create_refresh_token(token_data)
            
            tokens = {
                "access_token": access_token,
                "refresh_token": refresh_token,
                "token_type": "bearer",
                "expires_in": settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
                "user": {
                    "id": user["_id"],
                    "full_name": user["full_name"],
                    "email": user["email"],
                    "mobile": user["mobile"],
                    "is_active": user.get("is_active", True)
                }
            }
            
            return True, tokens, None
            
        except Exception as e:
            logger.error(f"Login error: {e}")
            return False, None, "Login failed. Please try again"
    
    def refresh_access_token(self, refresh_token: str) -> Tuple[bool, Optional[Dict[str, Any]], Optional[str]]:
        """
        Refresh access token using refresh token
        Returns: (success, tokens, error_message)
        """
        self._ensure_model()
        
        try:
            # Verify refresh token
            payload = security.verify_token(refresh_token, token_type="refresh")
            if not payload:
                return False, None, "Invalid or expired refresh token"
            
            # Get user from payload
            user_id = payload.get("sub")
            if not user_id:
                return False, None, "Invalid token payload"
            
            # Check if user exists and is active
            user = self.user_model.find_by_id(user_id)
            if not user:
                return False, None, "User not found"
            
            if not user.get("is_active", False):
                return False, None, "Account is deactivated"
            
            # Create new access token
            token_data = {"sub": user_id, "email": user["email"]}
            new_access_token = security.create_access_token(token_data)
            
            tokens = {
                "access_token": new_access_token,
                "token_type": "bearer"
            }
            
            return True, tokens, None
            
        except Exception as e:
            logger.error(f"Token refresh error: {e}")
            return False, None, "Token refresh failed"
    
    def get_current_user(self, token: str) -> Tuple[bool, Optional[Dict[str, Any]], Optional[str]]:
        """
        Get current user from access token
        Returns: (success, user_data, error_message)
        """
        self._ensure_model()
        
        try:
            # Verify access token
            payload = security.verify_token(token, token_type="access")
            if not payload:
                return False, None, "Invalid or expired token"
            
            # Get user from payload
            user_id = payload.get("sub")
            if not user_id:
                return False, None, "Invalid token payload"
            
            # Get user details
            user = self.user_model.get_user_profile(user_id)
            if not user:
                return False, None, "User not found"
            
            if not user.get("is_active", False):
                return False, None, "Account is deactivated"
            
            return True, user, None
            
        except Exception as e:
            logger.error(f"Get current user error: {e}")
            return False, None, "Authentication failed"

# Singleton instance - will initialize when first used
auth_service = AuthService()