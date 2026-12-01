from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field


class PurchaseOrderCreateRequest(BaseModel):
    supplier_id: str = Field(min_length=1, max_length=100)
    product_id: str = Field(min_length=1, max_length=100)
    quantity: int = Field(gt=0, strict=True)
    amount: float = Field(
        gt=0,
        allow_inf_nan=False,
        strict=True,
        description="Total purchase order amount in INR, not unit price.",
    )


class PurchaseOrderResponse(BaseModel):
    model_config = ConfigDict(extra="ignore")

    purchase_order_id: str
    supplier_id: str
    product_id: str
    quantity: int
    amount: float
    currency: str = "INR"
    status: str
    created_at: datetime
    updated_at: datetime
