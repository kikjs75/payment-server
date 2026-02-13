from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories import product_repo
from app.schemas.product import ProductCreate, ProductUpdate


async def create(session: AsyncSession, data: ProductCreate):
    return await product_repo.create_product(
        session, name=data.name, price=float(data.price), stock=data.stock
    )


async def get(session: AsyncSession, product_id: int):
    product = await product_repo.get_product(session, product_id)
    if not product:
        raise HTTPException(status_code=404, detail="상품을 찾을 수 없습니다.")
    return product


async def list_all(session: AsyncSession, offset: int, limit: int):
    return await product_repo.list_products(session, offset=offset, limit=limit)


async def update(session: AsyncSession, product_id: int, data: ProductUpdate):
    fields = data.model_dump(exclude_unset=True)
    if "price" in fields and fields["price"] is not None:
        fields["price"] = float(fields["price"])
    product = await product_repo.update_product(session, product_id, **fields)
    if not product:
        raise HTTPException(status_code=404, detail="상품을 찾을 수 없습니다.")
    return product
