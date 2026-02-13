from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.product import Product


async def create_product(session: AsyncSession, name: str, price: float, stock: int) -> Product:
    product = Product(name=name, price=price, stock=stock)
    session.add(product)
    await session.commit()
    await session.refresh(product)
    return product


async def get_product(session: AsyncSession, product_id: int) -> Product | None:
    return await session.get(Product, product_id)


async def list_products(session: AsyncSession, offset: int = 0, limit: int = 20) -> list[Product]:
    result = await session.execute(
        select(Product).order_by(Product.id).offset(offset).limit(limit)
    )
    return list(result.scalars().all())


async def update_product(session: AsyncSession, product_id: int, **fields) -> Product | None:
    product = await session.get(Product, product_id)
    if not product:
        return None
    for key, value in fields.items():
        if value is not None:
            setattr(product, key, value)
    await session.commit()
    await session.refresh(product)
    return product


async def deduct_stock(session: AsyncSession, product_id: int, quantity: int) -> bool:
    """원자적 재고 차감. SELECT FOR UPDATE + conditional UPDATE."""
    result = await session.execute(
        select(Product).where(Product.id == product_id).with_for_update()
    )
    product = result.scalar_one_or_none()
    if not product or product.stock < quantity:
        return False

    await session.execute(
        update(Product)
        .where(Product.id == product_id, Product.stock >= quantity)
        .values(stock=Product.stock - quantity)
    )
    return True
