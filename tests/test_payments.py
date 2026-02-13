import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_request_payment_returns_202(client: AsyncClient):
    res = await client.post("/api/v1/products", json={
        "name": "결제 상품", "price": 15000, "stock": 10,
    })
    product_id = res.json()["id"]

    res = await client.post("/api/v1/orders", json={
        "product_id": product_id, "quantity": 1,
    })
    order_id = res.json()["id"]

    res = await client.post("/api/v1/payments", json={"order_id": order_id})
    assert res.status_code == 202
    data = res.json()
    assert data["status"] == "processing"
    assert "payment_id" in data


@pytest.mark.asyncio
async def test_payment_status_query(client: AsyncClient):
    res = await client.post("/api/v1/products", json={
        "name": "조회 상품", "price": 20000, "stock": 5,
    })
    product_id = res.json()["id"]

    res = await client.post("/api/v1/orders", json={
        "product_id": product_id, "quantity": 1,
    })
    order_id = res.json()["id"]

    res = await client.post("/api/v1/payments", json={"order_id": order_id})
    payment_id = res.json()["payment_id"]

    res = await client.get(f"/api/v1/payments/{payment_id}")
    assert res.status_code == 200
    assert res.json()["status"] in ("processing", "success")


@pytest.mark.asyncio
async def test_duplicate_payment_rejected(client: AsyncClient):
    res = await client.post("/api/v1/products", json={
        "name": "중복 결제 상품", "price": 10000, "stock": 10,
    })
    product_id = res.json()["id"]

    res = await client.post("/api/v1/orders", json={
        "product_id": product_id, "quantity": 1,
    })
    order_id = res.json()["id"]

    res = await client.post("/api/v1/payments", json={"order_id": order_id})
    assert res.status_code == 202

    res = await client.post("/api/v1/payments", json={"order_id": order_id})
    assert res.status_code == 400
