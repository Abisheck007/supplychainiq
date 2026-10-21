from typing import Optional

from pydantic import BaseModel, Field


class SupplierResponse(BaseModel):
    supplier_id: str
    name: str
    contact_email: Optional[str] = None
    contact_phone: Optional[str] = None
    country: Optional[str] = None
    rating: Optional[float] = None
    lead_time_days: Optional[int] = None
    status: str = "active"


class SupplierQuery(BaseModel):
    supplier_id: str = Field(
        ...,
        min_length=1,
        description="Unique supplier identifier",
    )
