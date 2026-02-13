# FastAPI 비동기 결제 처리 서버 - 프로젝트 문서

---

## 1. 전체 아키텍처

```
┌──────────┐     ┌───────────────────────────────────┐     ┌────────────┐
│  Client  │────▶│           FastAPI Server           │────▶│ PostgreSQL │
└──────────┘     │                                     │     └────────────┘
                 │  ┌─────────┐  ┌──────────────────┐ │
                 │  │  Router  │  │ Background Worker │ │
                 │  │ (REST)   │  │ (asyncio Task)   │ │
                 │  └────┬────┘  └────────┬─────────┘ │
                 │       │                │            │
                 │  ┌────▼────────────────▼─────────┐ │
                 │  │      Service Layer             │ │
                 │  │  - PaymentService              │ │
                 │  │  - OrderService                │ │
                 │  │  - ProductService              │ │
                 │  └────────────┬───────────────────┘ │
                 │               │                     │
                 │  ┌────────────▼───────────────────┐ │
                 │  │      Repository Layer           │ │
                 │  │  (SQLAlchemy async + asyncpg)   │ │
                 │  └─────────────────────────────────┘ │
                 └───────────────────────────────────────┘
```

### 핵심 설계 결정

- **비동기 결제**: 결제 요청 시 즉시 `202 Accepted` 반환, `asyncio.create_task`로 백그라운드 처리
- **재고 동시성**: PostgreSQL `SELECT ... FOR UPDATE` + 트랜잭션으로 race condition 방지
- **DB 드라이버**: SQLAlchemy 2.0 async + asyncpg (connection pool 내장)

---

## 2. 폴더 구조

```
payment-server/
├── docker-compose.yml
├── Dockerfile
├── requirements.txt
├── alembic.ini
├── alembic/
│   ├── env.py
│   └── versions/
├── app/
│   ├── __init__.py
│   ├── main.py                 # FastAPI app 생성, lifespan
│   ├── config.py               # 환경변수 설정 (pydantic-settings)
│   ├── database.py             # async engine, session factory
│   ├── models/
│   │   ├── __init__.py
│   │   ├── product.py
│   │   ├── order.py
│   │   └── payment.py
│   ├── schemas/
│   │   ├── __init__.py
│   │   ├── product.py
│   │   ├── order.py
│   │   └── payment.py
│   ├── repositories/
│   │   ├── __init__.py
│   │   ├── product_repo.py
│   │   ├── order_repo.py
│   │   └── payment_repo.py
│   ├── services/
│   │   ├── __init__.py
│   │   ├── product_service.py
│   │   ├── order_service.py
│   │   └── payment_service.py
│   └── routers/
│       ├── __init__.py
│       ├── products.py
│       ├── orders.py
│       └── payments.py
└── tests/
    ├── conftest.py
    ├── test_products.py
    ├── test_orders.py
    └── test_payments.py
```

---

## 3. DB 스키마 및 인덱스 설계

### ERD

```
products        orders                payments
─────────       ──────────────        ──────────────
id (PK)    ◀──  product_id (FK)       id (PK)
name             id (PK)         ┌──  order_id (FK)
price            quantity         │    status
stock            total_price      │    amount
created_at       status ─────────┘    pg_provider_tx_id
updated_at       created_at           created_at
                 updated_at           updated_at
```

### DDL

```sql
CREATE TABLE products (
    id          BIGSERIAL PRIMARY KEY,
    name        VARCHAR(200) NOT NULL,
    price       NUMERIC(12, 2) NOT NULL CHECK (price > 0),
    stock       INTEGER NOT NULL DEFAULT 0 CHECK (stock >= 0),
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE orders (
    id          BIGSERIAL PRIMARY KEY,
    product_id  BIGINT NOT NULL REFERENCES products(id),
    quantity    INTEGER NOT NULL CHECK (quantity > 0),
    total_price NUMERIC(12, 2) NOT NULL,
    status      VARCHAR(20) NOT NULL DEFAULT 'pending',
                -- pending | payment_processing | paid | failed | cancelled
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE payments (
    id                 BIGSERIAL PRIMARY KEY,
    order_id           BIGINT NOT NULL REFERENCES orders(id),
    amount             NUMERIC(12, 2) NOT NULL,
    status             VARCHAR(20) NOT NULL DEFAULT 'pending',
                       -- pending | processing | success | failed
    pg_provider_tx_id  VARCHAR(100),
    created_at         TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at         TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

### 인덱스 설계

```sql
-- 주문 조회 최적화: 상태별 필터링이 빈번
CREATE INDEX idx_orders_status ON orders(status);

-- 결제 조회: order_id 기반 조회 + 상태 필터
CREATE INDEX idx_payments_order_id_status ON payments(order_id, status);

-- 상품 이름 검색 (LIKE 검색 대비)
CREATE INDEX idx_products_name_trgm ON products USING gin (name gin_trgm_ops);

-- 미처리 결제 조회 (partial index)
CREATE INDEX idx_payments_pending ON payments(created_at)
    WHERE status IN ('pending', 'processing');
```

### SQL 최적화 사례 (EXPLAIN ANALYZE 기반)

**문제 상황**: 주문 목록 조회 시 Seq Scan 발생

```sql
-- 개선 전
EXPLAIN ANALYZE
SELECT o.*, p.name
FROM orders o
JOIN products p ON p.id = o.product_id
WHERE o.status = 'pending'
ORDER BY o.created_at DESC
LIMIT 20;
-- Seq Scan on orders  (cost=1520..)

-- 개선: 복합 인덱스 추가
CREATE INDEX idx_orders_status_created ON orders(status, created_at DESC);
-- Index Scan Backward using idx_orders_status_created  (cost=0.29..45.12)
```

**재고 차감 동시성 보장 쿼리**:

```sql
BEGIN;
SELECT stock FROM products WHERE id = $1 FOR UPDATE;
-- application에서 stock >= quantity 검증
UPDATE products SET stock = stock - $2, updated_at = now()
    WHERE id = $1 AND stock >= $2;
COMMIT;
```

`UPDATE ... WHERE stock >= $2`의 affected rows가 0이면 재고 부족으로 처리 (이중 안전장치).

---

## 4. API 명세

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

## 5. 개발 순서 (WBS)

| 단계 | 작업 | 산출물 |
|------|------|--------|
| **1. 프로젝트 초기화** | Docker + docker-compose 구성, FastAPI 앱 골격, DB 연결 | `Dockerfile`, `docker-compose.yml`, `main.py`, `database.py` |
| **2. DB 스키마** | SQLAlchemy 모델 정의, Alembic 마이그레이션 | `models/`, `alembic/versions/` |
| **3. 상품 CRUD** | 상품 라우터 + 서비스 + 레포지토리 | `routers/products.py`, 관련 서비스/레포 |
| **4. 주문 생성 (재고 차감)** | `SELECT FOR UPDATE` 기반 동시성 안전 재고 차감 구현 | `routers/orders.py`, `order_service.py` |
| **5. 비동기 결제** | 202 반환 + 백그라운드 태스크 결제 처리 | `routers/payments.py`, `payment_service.py` |
| **6. SQL 최적화** | 인덱스 추가, EXPLAIN ANALYZE 검증, partial index 적용 | 마이그레이션 파일, 성능 테스트 기록 |
| **7. 테스트** | pytest-asyncio 기반 통합 테스트 (httpx.AsyncClient) | `tests/` |
| **8. 마무리** | 환경변수 정리, healthcheck, 에러 핸들링 점검 | `config.py` 보완 |

---

## 6. 실행 방법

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

## 7. 기술 스택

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
