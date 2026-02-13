import asyncio
import logging
import uuid

from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import async_session_factory
from app.repositories import order_repo, payment_repo

logger = logging.getLogger(__name__)


async def request_payment(session: AsyncSession, order_id: int):
    """결제 요청: 레코드 생성 후 백그라운드 태스크로 처리."""
    order = await order_repo.get_order(session, order_id)
    if not order:
        raise HTTPException(status_code=404, detail="주문을 찾을 수 없습니다.")
    if order.status != "pending":
        raise HTTPException(status_code=400, detail=f"결제 불가 상태입니다: {order.status}")

    await order_repo.update_order_status(session, order_id, "payment_processing")

    payment = await payment_repo.create_payment(
        session, order_id=order_id, amount=float(order.total_price)
    )
    await session.commit()
    await session.refresh(payment)

    asyncio.create_task(_process_payment_background(payment.id, order_id))

    return payment


async def get(session: AsyncSession, payment_id: int):
    payment = await payment_repo.get_payment(session, payment_id)
    if not payment:
        raise HTTPException(status_code=404, detail="결제를 찾을 수 없습니다.")
    return payment


async def _process_payment_background(payment_id: int, order_id: int) -> None:
    """백그라운드에서 실행되는 결제 처리 (PG사 연동 시뮬레이션)."""
    await asyncio.sleep(2)  # PG사 응답 대기 시뮬레이션

    async with async_session_factory() as session:
        try:
            pg_tx_id = f"pg_{uuid.uuid4().hex[:16]}"

            await payment_repo.update_payment(
                session, payment_id, status="success", pg_provider_tx_id=pg_tx_id
            )
            await order_repo.update_order_status(session, order_id, "paid")
            await session.commit()
            logger.info("결제 완료: payment_id=%d, tx=%s", payment_id, pg_tx_id)
        except Exception:
            await session.rollback()
            async with async_session_factory() as err_session:
                await payment_repo.update_payment(err_session, payment_id, status="failed")
                await order_repo.update_order_status(err_session, order_id, "failed")
                await err_session.commit()
            logger.exception("결제 처리 실패: payment_id=%d", payment_id)
