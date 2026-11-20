from pydantic import BaseModel, Field, ConfigDict


class PurchaseReplenishmentRequest(BaseModel):

    model_config = ConfigDict(str_strip_whitespace=True)

    product_id: str = Field(min_length=1)
    supplier_id: str = Field(min_length=1)
    quantity: int = Field(gt=0)
    amount: float = Field(gt=0)


class WorkflowResponse(BaseModel):
    success: bool
    workflow_id: str
    status: str
    message: str | None = None
    approval_id: str | None = None
