from pydantic import BaseModel, EmailStr, Field


class AdminInfo(BaseModel):
    email: EmailStr
    full_name: str
    tenant_id: str


class AppSettingsResponse(BaseModel):
    app_name: str
    app_env: str
    debug: bool
    api_v1_prefix: str
    access_token_expire_minutes: int
    jwt_algorithm: str
    mongo_db_name: str
    admin: AdminInfo


class ChangePasswordRequest(BaseModel):
    current_password: str
    new_password: str = Field(min_length=8)


class ChangePasswordResponse(BaseModel):
    message: str
