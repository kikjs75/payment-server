from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.order import Order


async def create_order(
    session: AsyncSession,
    product_id: int,
    quantity: int,
    total_price: float,
) -> Order:
    order = Order(
        product_id=product_id,
        quantity=quantity,
        total_price=total_price,
        status="pending",
    )
    session.add(order)
    await session.flush()
    return order


async def get_order(session: AsyncSession, order_id: int) -> Order | None:
    return await session.get(Order, order_id)


async def list_orders(session: AsyncSession, offset: int = 0, limit: int = 20) -> list[Order]:
    result = await session.execute(
        select(Order).order_by(Order.created_at.desc()).offset(offset).limit(limit)
    )
    return list(result.scalars().all())


async def update_order_status(session: AsyncSession, order_id: int, status: str) -> None:
    order = await session.get(Order, order_id)
    if order:
        order.status = status
