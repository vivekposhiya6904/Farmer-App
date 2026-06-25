# app/schemas/auth_schema.py
from pydantic import BaseModel, Field, EmailStr, validator
from typing import Optional
import re

class UserRegisterSchema(BaseModel):
    """User registration request schema"""
    full_name: str = Field(..., min_length=2, max_length=100)
    email: EmailStr
    mobile: str = Field(..., min_length=10, max_length=10)
    password: str = Field(..., min_length=8)
    confirm_password: str = Field(..., min_length=8)
    
    @validator('full_name')
    def validate_full_name(cls, v):
        if not v.strip():
            raise ValueError('Full name cannot be empty')
        if len(v.strip()) < 2:
            raise ValueError('Full name must be at least 2 characters')
        return v.strip()
    
    @validator('mobile')
    def validate_mobile(cls, v):
        if not re.match(r'^[6-9]\d{9}$', v):
            raise ValueError('Mobile number must be 10 digits starting with 6,7,8, or 9')
        return v
    
    @validator('password')
    def validate_password(cls, v):
        if len(v) < 8:
            raise ValueError('Password must be at least 8 characters')
        if not re.search(r'[A-Z]', v):
            raise ValueError('Password must contain at least one uppercase letter')
        if not re.search(r'[a-z]', v):
            raise ValueError('Password must contain at least one lowercase letter')
        if not re.search(r'\d', v):
            raise ValueError('Password must contain at least one digit')
        if not re.search(r'[!@#$%^&*(),.?":{}|<>]', v):
            raise ValueError('Password must contain at least one special character')
        return v
    
    @validator('confirm_password')
    def validate_confirm_password(cls, v, values):
        if 'password' in values and v != values['password']:
            raise ValueError('Passwords do not match')
        return v

class UserLoginSchema(BaseModel):
    """User login request schema"""
    email: EmailStr
    password: str = Field(..., min_length=8)

class RefreshTokenSchema(BaseModel):
    """Refresh token request schema"""
    refresh_token: str

class UserInfoSchema(BaseModel):
    """UserInfo schema for registration response"""
    id: str
    full_name: str
    email: str
    mobile: str
    is_active: bool

class TokenResponseSchema(BaseModel):
    """Token response schema"""
    access_token: str
    refresh_token: Optional[str] = None
    token_type: str = "bearer"
    expires_in: Optional[int] = None
    user: Optional[UserInfoSchema] = None

class UserResponseSchema(BaseModel):
    """User profile response schema"""
    id: str
    full_name: str
    email: str
    mobile: str
    is_active: bool
    created_at: str
    
    class Config:
        json_schema_extra = {  # Changed from schema_extra to json_schema_extra for Pydantic V2
            "example": {
                "id": "507f1f77bcf86cd799439011",
                "full_name": "John Doe",
                "email": "john@example.com",
                "mobile": "9876543210",
                "is_active": True,
                "created_at": "2024-01-01T00:00:00"
            }
        }

class ErrorResponseSchema(BaseModel):
    """Error response schema"""
    detail: str
    status_code: int

class SuccessResponseSchema(BaseModel):
    """Success response schema"""
    message: str
    data: Optional[dict] = None

class UserRegisterResponseSchema(BaseModel):
    """User registration response schema"""
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int
    user: UserInfoSchema