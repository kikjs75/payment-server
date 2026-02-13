from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel


class PaymentRequest(BaseModel):
    order_id: int


class PaymentAccepted(BaseModel):
    payment_id: int
    status: str
    message: str


class PaymentResponse(BaseModel):
    id: int
    order_id: int
    amount: Decimal
    status: str
    pg_provider_tx_id: str | None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}
