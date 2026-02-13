from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_session
from app.schemas.payment import PaymentAccepted, PaymentRequest, PaymentResponse
from app.services import payment_service

router = APIRouter(prefix="/api/v1/payments", tags=["payments"])


@router.post("", response_model=PaymentAccepted, status_code=202)
async def request_payment(
    data: PaymentRequest,
    session: AsyncSession = Depends(get_session),
):
    payment = await payment_service.request_payment(session, data.order_id)
    return PaymentAccepted(
        payment_id=payment.id,
        status="processing",
        message=f"결제가 접수되었습니다. GET /api/v1/payments/{payment.id} 로 상태를 확인하세요.",
    )


@router.get("/{payment_id}", response_model=PaymentResponse)
async def get_payment(
    payment_id: int,
    session: AsyncSession = Depends(get_session),
):
    return await payment_service.get(session, payment_id)
