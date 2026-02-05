# Tile Orders API

Backend test assignment: a fully containerized FastAPI application with order management, tile price scraping, SOAP support, and full-text search via Manticore Search.

## Quick Start

```bash
# Clone and start
docker compose up -d --build

# Or using Make
make up
```

The API is available at `http://localhost:8000` (configurable via `APP_PORT` in `.env`).

Swagger UI: `http://localhost:8000/docs`

## Configuration

Copy `.env.example` to `.env` and adjust as needed:

| Variable         | Default                                                              | Description               |
|------------------|----------------------------------------------------------------------|---------------------------|
| `APP_PORT`       | `8000`                                                               | HTTP port for the API     |
| `POSTGRES_DB`    | `tile_orders`                                                        | PostgreSQL database name  |
| `POSTGRES_USER`  | `tile_user`                                                          | PostgreSQL user           |
| `POSTGRES_PASSWORD` | `tile_secret`                                                     | PostgreSQL password       |
| `DATABASE_URL`   | `postgresql+asyncpg://tile_user:tile_secret@db:5432/tile_orders`     | Full DB connection string |
| `MANTICORE_HOST` | `manticore`                                                          | Manticore Search host     |
| `MANTICORE_PORT` | `9308`                                                               | Manticore HTTP port       |

## Endpoints

### 1. GET `/scrape` — Scrape tile price

Scrapes a product page on tile.expert and extracts the price in euros.

**Query parameters:**
- `factory` (required) — factory slug, e.g. `marca-corona`
- `collection` (required) — collection slug, e.g. `arteseta`
- `article` (required) — article slug, e.g. `k263-arteseta-camoscio-s000628660`

**Example:**
```bash
curl "http://localhost:8000/scrape?factory=marca-corona&collection=arteseta&article=k263-arteseta-camoscio-s000628660"
```

**Response:**
```json
{
  "price": 59.99,
  "factory": "marca-corona",
  "collection": "arteseta",
  "article": "k263-arteseta-camoscio-s000628660"
}
```

### 2. GET `/orders/stats` — Order statistics

Returns order counts grouped by day, month, or year, with pagination.

**Query parameters:**
- `group_by` — `day`, `month`, or `year` (default: `month`)
- `page` — page number (default: 1)
- `per_page` — items per page, 1–100 (default: 10)

**Example:**
```bash
curl "http://localhost:8000/orders/stats?group_by=month&page=1&per_page=5"
```

**Response:**
```json
{
  "data": [
    {"period": "2024-03", "order_count": 3},
    {"period": "2024-02", "order_count": 2},
    {"period": "2024-01", "order_count": 2}
  ],
  "pagination": {
    "current_page": 1,
    "per_page": 5,
    "total_pages": 1,
    "total_count": 3
  }
}
```

### 3. POST `/soap/orders` — Create order (SOAP)

Accepts a SOAP XML envelope to create a new order.

**Headers:** `Content-Type: text/xml`

**Example:**
```bash
curl -X POST http://localhost:8000/soap/orders \
  -H "Content-Type: text/xml" \
  -d '<?xml version="1.0" encoding="UTF-8"?>
<soapenv:Envelope xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
                  xmlns:ord="http://tile.expert/orders">
  <soapenv:Body>
    <ord:CreateOrder>
      <ord:hash>unique_hash_32_characters_long!</ord:hash>
      <ord:token>user_token_value</ord:token>
      <ord:name>My New Order</ord:name>
      <ord:email>customer@example.com</ord:email>
      <ord:client_name>Mario</ord:client_name>
      <ord:client_surname>Rossi</ord:client_surname>
      <ord:pay_type>1</ord:pay_type>
      <ord:locale>it</ord:locale>
    </ord:CreateOrder>
  </soapenv:Body>
</soapenv:Envelope>'
```

**Response (XML):**
```xml
<soapenv:Envelope ...>
  <soapenv:Body>
    <ord:CreateOrderResponse>
      <ord:success>true</ord:success>
      <ord:order_id>8</ord:order_id>
      <ord:message>Order created successfully</ord:message>
    </ord:CreateOrderResponse>
  </soapenv:Body>
</soapenv:Envelope>
```

### 4. GET `/orders/{order_id}` — Get order by ID

Returns a single order with its articles.

**Example:**
```bash
curl http://localhost:8000/orders/1
```

**Response:**
```json
{
  "id": 1,
  "hash": "a1b2c3d4e5f6a1b2c3d4e5f6a1b2c3d4",
  "number": "ORD-001",
  "status": 1,
  "email": "john@example.com",
  "client_name": "John",
  "client_surname": "Doe",
  "name": "Order 001",
  "description": "First test order",
  "locale": "it",
  "currency": "EUR",
  "delivery": 25.5,
  "create_date": "2024-01-15T10:30:00",
  "update_date": "2024-01-15T10:30:00",
  "articles": [
    {
      "id": 1,
      "article_id": 101,
      "amount": 5.0,
      "price": 59.99,
      "price_eur": 59.99,
      "currency": "EUR",
      "measure": "m",
      "weight": 12.5,
      "swimming_pool": false
    }
  ]
}
```

### 5. GET `/search` — Full-text search (Manticore)

Search orders by name, description, client name, or email.

**Query parameters:**
- `q` (required) — search query
- `limit` — max results, 1–100 (default: 10)

**Example:**
```bash
curl "http://localhost:8000/search?q=tiles&limit=5"
```

## Running Tests

```bash
# Unit tests (no infrastructure needed)
docker compose exec app pytest tests/test_soap.py tests/test_scraper.py -v

# All tests (requires running DB and Manticore)
make test
```

## Project Structure

```
.
├── app/
│   ├── __init__.py
│   ├── config.py          # Settings from environment variables
│   ├── database.py        # SQLAlchemy async engine / session
│   ├── main.py            # FastAPI app with all routes
│   ├── manticore.py       # Manticore Search client
│   ├── models.py          # SQLAlchemy ORM models
│   ├── schemas.py         # Pydantic request/response schemas
│   ├── scraper.py         # tile.expert price scraper
│   └── soap.py            # SOAP XML parsing / response builder
├── db/
│   ├── dump_original.sql  # Original MySQL dump (as downloaded)
│   ├── dump_improved.sql  # Improved PostgreSQL schema (see below)
│   └── init.sql           # DB init script with seed data
├── manticore/
│   └── manticore.conf     # Manticore Search configuration
├── tests/
│   ├── conftest.py
│   ├── test_endpoints.py  # Integration tests
│   ├── test_scraper.py    # Scraper unit tests (mocked HTTP)
│   └── test_soap.py       # SOAP parsing unit tests
├── .env.example
├── .gitignore
├── docker-compose.yml
├── Dockerfile
├── Makefile
├── README.md
└── requirements.txt
```

## Database Dump Analysis

The original dump (`db/dump_original.sql`) is a MySQL schema with several structural issues. Below is a detailed list of problems found, and how they are addressed in the improved schema (`db/dump_improved.sql`).

### Issues Found

1. **`DOUBLE` used for monetary values** — Columns `delivery`, `price`, `price_eur`, `cur_rate`, `delivery_price_euro`, `weight`, `amount`, `packaging_count`, `pallet`, `packaging`, and `weight_gross` all use `DOUBLE`. Floating-point types cause rounding errors with currency (e.g. `0.1 + 0.2 ≠ 0.3`). **Fix:** Changed to `NUMERIC(12,2)` for money and `NUMERIC(12,3)` / `NUMERIC(10,3)` for weights and quantities.

2. **No foreign key constraint** — `orders_article.orders_id` logically references `orders.id` but has no `FOREIGN KEY` constraint. The database cannot enforce referential integrity; orphan rows in `orders_article` are possible. **Fix:** Added `FOREIGN KEY (orders_id) REFERENCES orders(id) ON DELETE CASCADE`.

3. **`orders_article.orders_id` is nullable** — A line item without an order makes no sense. **Fix:** Changed to `NOT NULL`.

4. **Misleading column comment** — `orders_article.article_id` is commented as `'ID коллекции'` (collection ID), but the column name and usage indicate it's an article ID. **Fix:** Corrected the comment.

5. **Non-descriptive index names** — Indexes are named `IDX_1`, `IDX_2`, `IDX_318C0B7C7294869C`, etc. This makes debugging and migration work harder. **Fix:** Renamed to descriptive names like `idx_orders_user_id`, `idx_orders_article_orders_id`.

6. **Redundant index** — `IDX_3` indexes `(create_date)` alone, but `IDX_4` already indexes `(create_date, status)`. A composite index with `create_date` as the leading column already serves queries that filter only by `create_date`. **Fix:** Removed the single-column index; kept only the composite one.

7. **`hash` column not unique** — The `hash` field is described as "order hash" and should uniquely identify an order, but `IDX_5` is a non-unique index. **Fix:** Added `UNIQUE` constraint on `hash`.

8. **Missing index on `token`** — The `token` column is used to identify users but has no index, causing full table scans for lookups. **Fix:** Added `idx_orders_token`.

9. **`tinyint(1)` instead of proper boolean** — Multiple boolean-like columns (`address_equal`, `bank_transfer_requested`, `accept_pay`, etc.) use `tinyint(1)`. While MySQL convention, it's semantically unclear. **Fix:** Changed to `BOOLEAN` (PostgreSQL native type).

10. **`LONGTEXT` for structured data** — `warehouse_data` and `bank_details` use `LONGTEXT` but contain structured data (addresses, bank info). **Fix:** Changed to `JSONB` for queryability and validation.

11. **`manager_email` VARCHAR(30)** — Many valid email addresses exceed 30 characters. **Fix:** Increased to `VARCHAR(100)`.

12. **`manager_name` VARCHAR(20)** — Too short for many real names. **Fix:** Increased to `VARCHAR(50)`.

13. **`number` VARCHAR(10)** — Order numbers can exceed 10 characters in many systems. **Fix:** Increased to `VARCHAR(20)`.

14. **`measure` inconsistent between tables** — `orders.measure` is `VARCHAR(3)` but `orders_article.measure` is `VARCHAR(2)`. **Fix:** Made both `VARCHAR(3)`.

15. **MySQL-specific syntax** — `auto_increment`, `tinyint(1)`, `longtext`, `avg_row_length`, `comment` on tables are MySQL-only features that don't work in PostgreSQL or other databases. **Fix:** Rewrote using PostgreSQL-compatible syntax (`SERIAL`, `BOOLEAN`, `TEXT`/`JSONB`, `COMMENT ON`).
