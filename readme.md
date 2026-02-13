# FastAPI 비동기 결제 처리 서버 - 프로젝트 문서

---

## 1. 전체 아키텍처

- **비동기 결제**: 결제 요청 시 즉시 `202 Accepted` 반환, `asyncio.create_task`로 백그라운드 처리
- **재고 동시성**: PostgreSQL `SELECT ... FOR UPDATE` + 트랜잭션으로 race condition 방지
- **DB 드라이버**: SQLAlchemy 2.0 async + asyncpg (connection pool 내장)

---

## 2. API 명세

### Products

| Method  | Path                      | Description              | Response |
|---------|---------------------------|--------------------------|----------|
| `POST`  | `/api/v1/products`        | 상품 등록                | `201`    |
| `GET`   | `/api/v1/products`        | 상품 목록 (페이지네이션) | `200`    |
| `GET`   | `/api/v1/products/{id}`   | 상품 상세                | `200`    |
| `PATCH` | `/api/v1/products/{id}`   | 상품 수정 (재고 포함)    | `200`    |

### Orders

| Method | Path                    | Description                | Response |
|--------|-------------------------|----------------------------|----------|
| `POST` | `/api/v1/orders`        | 주문 생성 (재고 차감)      | `201`    |
| `GET`  | `/api/v1/orders`        | 주문 목록                  | `200`    |
| `GET`  | `/api/v1/orders/{id}`   | 주문 상세 (결제 상태 포함) | `200`    |

#### `POST /api/v1/orders` 요청/응답

```json
// Request
{ "product_id": 1, "quantity": 2 }

// Response 201
{
  "id": 10,
  "product_id": 1,
  "quantity": 2,
  "total_price": "59800.00",
  "status": "pending",
  "created_at": "2026-02-13T10:00:00Z",
  "updated_at": "2026-02-13T10:00:00Z"
}
```

### Payments (비동기 처리)

| Method | Path                     | Description              | Response         |
|--------|--------------------------|--------------------------|------------------|
| `POST` | `/api/v1/payments`       | 결제 요청 (비동기)       | **`202 Accepted`** |
| `GET`  | `/api/v1/payments/{id}`  | 결제 상태 조회 (polling) | `200`            |

#### `POST /api/v1/payments` 요청/응답

```json
// Request
{ "order_id": 10 }

// Response 202
{
  "payment_id": 5,
  "status": "processing",
  "message": "결제가 접수되었습니다. GET /api/v1/payments/5 로 상태를 확인하세요."
}
```

#### 서버 내부 결제 흐름

1. payment 레코드 생성 (status=processing)
2. order status → `payment_processing`
3. `202` 즉시 반환
4. `asyncio.create_task(process_payment(payment_id))` 로 백그라운드 처리
5. PG사 연동 시뮬레이션 (2초 대기) 후 status 갱신 (success/failed)

### Health Check

| Method | Path      | Description | Response |
|--------|-----------|-------------|----------|
| `GET`  | `/health` | 서버 상태   | `200`    |

---

## 3. 실행 방법

### Docker Compose로 실행

```bash
cd payment-server
docker compose up --build
```

- API 서버: `http://localhost:8000`
- Swagger UI: `http://localhost:8000/docs`
- Health Check: `http://localhost:8000/health`

### 사용 예시

```bash
# 1. 상품 등록
curl -X POST http://localhost:8000/api/v1/products \
  -H "Content-Type: application/json" \
  -d '{"name": "노트북", "price": 1500000, "stock": 50}'

# 2. 주문 생성 (재고 자동 차감)
curl -X POST http://localhost:8000/api/v1/orders \
  -H "Content-Type: application/json" \
  -d '{"product_id": 1, "quantity": 2}'

# 3. 결제 요청 (202 반환, 백그라운드 처리)
curl -X POST http://localhost:8000/api/v1/payments \
  -H "Content-Type: application/json" \
  -d '{"order_id": 1}'

# 4. 결제 상태 확인 (polling)
curl http://localhost:8000/api/v1/payments/1
```

---

## 4. 기술 스택

| 구분 | 기술 | 버전 |
|------|------|------|
| Framework | FastAPI | 0.115.0 |
| ASGI Server | Uvicorn | 0.30.6 |
| ORM | SQLAlchemy (async) | 2.0.35 |
| DB Driver | asyncpg | 0.29.0 |
| Database | PostgreSQL | 16 |
| Config | pydantic-settings | 2.5.2 |
| Migration | Alembic | 1.13.3 |
| Test | pytest + pytest-asyncio + httpx | - |
| Container | Docker + Docker Compose | - |
