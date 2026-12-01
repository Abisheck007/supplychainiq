from pydantic import BaseModel, Field, ConfigDict, model_validator
from app.schemas.procurement_pricing import calculate_total


class PurchaseReplenishmentRequest(BaseModel):

    model_config = ConfigDict(str_strip_whitespace=True)

    product_id: str = Field(min_length=1)
    supplier_id: str = Field(min_length=1)
    quantity: int = Field(gt=0, strict=True)
    amount: float = Field(
        gt=0,
        allow_inf_nan=False,
        strict=True,
        description="Unit price in INR; workflow calculates the total order value.",
    )

    @model_validator(mode="after")
    def validate_pricing(self):
        calculate_total(self.quantity, self.amount)
        return self


class WorkflowResponse(BaseModel):
    success: bool
    workflow_id: str
    status: str
    message: str | None = None
    approval_id: str | None = None
