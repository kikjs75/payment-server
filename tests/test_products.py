import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_create_and_get_product(client: AsyncClient):
    res = await client.post("/api/v1/products", json={
        "name": "테스트 상품",
        "price": 29900,
        "stock": 100,
    })
    assert res.status_code == 201
    data = res.json()
    assert data["name"] == "테스트 상품"
    assert data["stock"] == 100

    res = await client.get(f"/api/v1/products/{data['id']}")
    assert res.status_code == 200
    assert res.json()["name"] == "테스트 상품"


@pytest.mark.asyncio
async def test_list_products(client: AsyncClient):
    await client.post("/api/v1/products", json={"name": "A", "price": 1000, "stock": 10})
    await client.post("/api/v1/products", json={"name": "B", "price": 2000, "stock": 20})

    res = await client.get("/api/v1/products")
    assert res.status_code == 200
    assert len(res.json()) >= 2


@pytest.mark.asyncio
async def test_update_product(client: AsyncClient):
    res = await client.post("/api/v1/products", json={"name": "Old", "price": 1000, "stock": 5})
    pid = res.json()["id"]

    res = await client.patch(f"/api/v1/products/{pid}", json={"name": "New", "stock": 50})
    assert res.status_code == 200
    assert res.json()["name"] == "New"
    assert res.json()["stock"] == 50
