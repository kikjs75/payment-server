import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_create_order_deducts_stock(client: AsyncClient):
    res = await client.post("/api/v1/products", json={
        "name": "재고 상품", "price": 10000, "stock": 5,
    })
    product_id = res.json()["id"]

    res = await client.post("/api/v1/orders", json={
        "product_id": product_id, "quantity": 3,
    })
    assert res.status_code == 201
    assert res.json()["quantity"] == 3
    assert float(res.json()["total_price"]) == 30000.0

    res = await client.get(f"/api/v1/products/{product_id}")
    assert res.json()["stock"] == 2


@pytest.mark.asyncio
async def test_order_fails_on_insufficient_stock(client: AsyncClient):
    res = await client.post("/api/v1/products", json={
        "name": "품절 상품", "price": 5000, "stock": 1,
    })
    product_id = res.json()["id"]

    res = await client.post("/api/v1/orders", json={
        "product_id": product_id, "quantity": 10,
    })
    assert res.status_code == 409
