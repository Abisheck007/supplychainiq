from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


class InventoryResponse(BaseModel):
    model_config = ConfigDict(extra="ignore")

    product_id: str
    quantity: int = Field(default=0, ge=0)
    warehouse: Optional[str] = None
    status: str = "unknown"
