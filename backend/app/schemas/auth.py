from pydantic import BaseModel, Field, EmailStr
from typing import Optional, List
from datetime import datetime
from uuid import UUID


class UserCreate(BaseModel):
    """Schema for user creation"""
    email: EmailStr = Field(..., description="User email")
    username: str = Field(..., min_length=3, max_length=100, description="Username")
    password: str = Field(..., min_length=8, max_length=255, description="Password")
    full_name: Optional[str] = Field(None, max_length=255, description="Full name")


class UserUpdate(BaseModel):
    """Schema for user update"""
    email: Optional[EmailStr] = None
    username: Optional[str] = Field(None, min_length=3, max_length=100)
    full_name: Optional[str] = Field(None, max_length=255)
    is_active: Optional[bool] = None


class UserResponse(BaseModel):
    """User response schema"""
    id: UUID
    email: str
    username: str
    full_name: Optional[str]
    is_active: bool
    is_superuser: bool
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True


class UserLogin(BaseModel):
    """User login schema"""
    username: str = Field(..., description="Username or email")
    password: str = Field(..., description="Password")


class TokenResponse(BaseModel):
    """Token response schema"""
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    user: UserResponse


class APIKeyCreate(BaseModel):
    """Schema for API key creation"""
    key_name: str = Field(..., min_length=1, max_length=255, description="Key name")
    permissions: List[str] = Field(default_factory=list, description="API permissions")
    expires_at: Optional[datetime] = Field(None, description="Expiration time")


class APIKeyResponse(BaseModel):
    """API key response schema"""
    id: UUID
    key_name: str
    key_prefix: str
    permissions: List[str]
    is_active: bool
    last_used_at: Optional[datetime]
    expires_at: Optional[datetime]
    created_at: datetime
    
    class Config:
        from_attributes = True


class APIKeyWithSecret(BaseModel):
    """API key response with secret"""
    id: UUID
    key_name: str
    api_key: str  # This will only be shown once upon creation
    permissions: List[str]
    expires_at: Optional[datetime]
    created_at: datetime


class PasswordResetRequest(BaseModel):
    """Password reset request schema"""
    email: EmailStr = Field(..., description="User email")


class PasswordResetConfirm(BaseModel):
    """Password reset confirmation schema"""
    token: str = Field(..., description="Reset token")
    new_password: str = Field(..., min_length=8, max_length=255, description="New password")