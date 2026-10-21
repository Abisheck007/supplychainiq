from datetime import datetime

from pydantic import BaseModel, EmailStr, Field

from app.core.security.roles import UserRole


class UserCreate(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8)
    full_name: str = Field(min_length=2, max_length=100)
    tenant_id: str
    role: UserRole = UserRole.VIEWER


class UserResponse(BaseModel):
    id: str
    email: EmailStr
    full_name: str
    tenant_id: str
    role: UserRole
    is_active: bool
    created_at: datetime
