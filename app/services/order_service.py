from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories import order_repo, product_repo
from app.schemas.order import OrderCreate


async def create(session: AsyncSession, data: OrderCreate):
    product = await product_repo.get_product(session, data.product_id)
    if not product:
        raise HTTPException(status_code=404, detail="상품을 찾을 수 없습니다.")

    deducted = await product_repo.deduct_stock(session, data.product_id, data.quantity)
    if not deducted:
        raise HTTPException(status_code=409, detail="재고가 부족합니다.")

    total_price = float(product.price) * data.quantity
    order = await order_repo.create_order(
        session,
        product_id=data.product_id,
        quantity=data.quantity,
        total_price=total_price,
    )
    await session.commit()
    await session.refresh(order)
    return order


async def get(session: AsyncSession, order_id: int):
    order = await order_repo.get_order(session, order_id)
    if not order:
        raise HTTPException(status_code=404, detail="주문을 찾을 수 없습니다.")
    return order


async def list_all(session: AsyncSession, offset: int, limit: int):
    return await order_repo.list_orders(session, offset=offset, limit=limit)
