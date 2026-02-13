from sqlalchemy.ext.asyncio import AsyncSession

from app.models.payment import Payment


async def create_payment(session: AsyncSession, order_id: int, amount: float) -> Payment:
    payment = Payment(order_id=order_id, amount=amount, status="processing")
    session.add(payment)
    await session.flush()
    return payment


async def get_payment(session: AsyncSession, payment_id: int) -> Payment | None:
    return await session.get(Payment, payment_id)


async def update_payment(
    session: AsyncSession,
    payment_id: int,
    status: str,
    pg_provider_tx_id: str | None = None,
) -> None:
    payment = await session.get(Payment, payment_id)
    if payment:
        payment.status = status
        if pg_provider_tx_id:
            payment.pg_provider_tx_id = pg_provider_tx_id
