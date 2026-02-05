import hashlib
import logging
import math
import uuid
from contextlib import asynccontextmanager
from datetime import datetime

from fastapi import FastAPI, Depends, HTTPException, Query, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.config import settings
from app.database import get_db
from app.manticore import ensure_index, index_order, search_orders
from app.models import Order, OrderArticle
from app.schemas import (
    OrderOut,
    OrderStatsResponse,
    OrderStatItem,
    PaginationMeta,
    ScrapeResponse,
    SearchResult,
)
from app.scraper import scrape_tile_price
from app.soap import parse_soap_order, build_soap_response

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup: ensure Manticore index exists and sync existing orders
    await ensure_index()
    await sync_orders_to_manticore()
    yield


async def sync_orders_to_manticore():
    """Index all existing orders into Manticore on startup."""
    from app.database import async_session
    try:
        async with async_session() as session:
            result = await session.execute(select(Order))
            orders = result.scalars().all()
            for order in orders:
                await index_order(
                    order_id=order.id,
                    name=order.name,
                    description=order.description,
                    client_name=order.client_name,
                    email=order.email,
                    status=order.status,
                )
            logger.info("Synced %d orders to Manticore", len(orders))
    except Exception as e:
        logger.warning("Could not sync orders to Manticore: %s", e)


app = FastAPI(
    title="Tile Orders API",
    description=(
        "Backend test assignment: tile price scraping, order management "
        "with SOAP and REST endpoints, order statistics, and full-text search via Manticore."
    ),
    version="1.0.0",
    lifespan=lifespan,
)


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    errors = {}
    for err in exc.errors():
        field = ".".join(str(loc) for loc in err["loc"] if loc != "query" and loc != "path" and loc != "body")
        errors[field] = err["msg"]
    return JSONResponse(
        status_code=422,
        content={"message": "Validation Error", "errors": errors},
    )


@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    return JSONResponse(
        status_code=exc.status_code,
        content={"message": exc.detail},
    )


@app.exception_handler(Exception)
async def general_exception_handler(request: Request, exc: Exception):
    logger.error("Unhandled exception: %s", exc)
    return JSONResponse(
        status_code=500,
        content={"message": "Internal server error"},
    )


# ---------------------------------------------------------------------------
# 1. GET /scrape — scrape tile.expert product price
# ---------------------------------------------------------------------------

@app.get(
    "/scrape",
    response_model=ScrapeResponse,
    tags=["Scraping"],
    summary="Scrape tile price from tile.expert",
    description=(
        "Accepts factory, collection, and article as query parameters, "
        "scrapes the product page on tile.expert, and returns the price in euros."
    ),
)
async def scrape_price(
    factory: str = Query(..., description="Factory slug, e.g. marca-corona"),
    collection: str = Query(..., description="Collection slug, e.g. arteseta"),
    article: str = Query(..., description="Article slug, e.g. k263-arteseta-camoscio-s000628660"),
):
    import re
    slug_pattern = re.compile(r"^[a-zA-Z][a-zA-Z0-9\-]*$")

    errors = {}
    if not factory.strip():
        errors["factory"] = "Factory is required"
    elif not slug_pattern.match(factory.strip()):
        errors["factory"] = "Must be a valid slug (e.g. marca-corona), not a number"
    if not collection.strip():
        errors["collection"] = "Collection is required"
    elif not slug_pattern.match(collection.strip()):
        errors["collection"] = "Must be a valid slug (e.g. arteseta), not a number"
    if not article.strip():
        errors["article"] = "Article is required"
    elif not slug_pattern.match(article.strip()):
        errors["article"] = "Must be a valid slug (e.g. k263-arteseta-camoscio-s000628660), not a number"
    if errors:
        return JSONResponse(
            status_code=422,
            content={"message": "Validation Error", "errors": errors},
        )

    try:
        price = await scrape_tile_price(factory, collection, article)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Failed to scrape tile.expert: {e}")

    return ScrapeResponse(
        price=price,
        factory=factory,
        collection=collection,
        article=article,
    )


# ---------------------------------------------------------------------------
# 2. GET /orders/stats — order statistics with pagination and grouping
# ---------------------------------------------------------------------------

@app.get(
    "/orders/stats",
    response_model=OrderStatsResponse,
    tags=["Orders"],
    summary="Order statistics grouped by period",
    description=(
        "Returns order counts grouped by day, month, or year, "
        "with pagination support (page, per_page)."
    ),
)
async def order_stats(
    group_by: str = Query("month", description="Grouping: day, month, or year"),
    page: str = Query("1", description="Page number"),
    per_page: str = Query("10", description="Items per page"),
    db: AsyncSession = Depends(get_db),
):
    errors = {}
    if group_by not in ("day", "month", "year"):
        errors["group_by"] = "Must be one of: day, month, year"
    try:
        page = int(page)
    except (ValueError, TypeError):
        errors["page"] = "Must be a valid integer"
    else:
        if page < 1:
            errors["page"] = "Must be greater than or equal to 1"
    try:
        per_page = int(per_page)
    except (ValueError, TypeError):
        errors["per_page"] = "Must be a valid integer"
    else:
        if per_page < 1 or per_page > 100:
            errors["per_page"] = "Must be between 1 and 100"
    if errors:
        return JSONResponse(
            status_code=422,
            content={"message": "Validation Error", "errors": errors},
        )

    # MySQL DATE_FORMAT patterns
    fmt_map = {"day": "%Y-%m-%d", "month": "%Y-%m", "year": "%Y"}
    fmt = fmt_map[group_by]

    # Count total distinct periods
    period_expr = func.date_format(Order.create_date, fmt)
    count_q = select(func.count(func.distinct(period_expr)))
    total_count_result = await db.execute(count_q)
    total_count = total_count_result.scalar() or 0
    total_pages = max(1, math.ceil(total_count / per_page))

    # Get grouped data with pagination
    period_col = period_expr.label("period")
    q = (
        select(period_col, func.count(Order.id).label("order_count"))
        .group_by(period_col)
        .order_by(period_col.desc())
        .offset((page - 1) * per_page)
        .limit(per_page)
    )
    result = await db.execute(q)
    rows = result.all()

    data = [
        OrderStatItem(period=row.period, order_count=row.order_count)
        for row in rows
    ]

    return OrderStatsResponse(
        data=data,
        pagination=PaginationMeta(
            current_page=page,
            per_page=per_page,
            total_pages=total_pages,
            total_count=total_count,
        ),
    )


# ---------------------------------------------------------------------------
# 3. POST /soap/orders — SOAP endpoint to create an order
# ---------------------------------------------------------------------------

@app.post(
    "/soap/orders",
    tags=["SOAP"],
    summary="Create order via SOAP XML",
    description=(
        "Accepts a SOAP XML envelope with order data in the body and creates a new order. "
        "Returns a SOAP XML response with the created order ID."
    ),
    response_class=Response,
)
async def create_order_soap(
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    body = await request.body()
    content_type = request.headers.get("content-type", "")
    if "xml" not in content_type and "soap" not in content_type.lower():
        return JSONResponse(
            status_code=415,
            content={"message": "Validation Error", "errors": {"Content-Type": "Must be text/xml or application/soap+xml"}},
        )

    try:
        fields = parse_soap_order(body)
    except Exception as e:
        error_resp = build_soap_response(0, success=False, message=f"Invalid SOAP request: {e}")
        return Response(content=error_resp, media_type="text/xml", status_code=400)

    # Generate hash if not provided
    order_hash = fields.get("hash") or hashlib.md5(uuid.uuid4().bytes).hexdigest()
    token = fields.get("token", "")

    order = Order(
        hash=order_hash,
        token=token,
        name=fields.get("name", "Untitled Order"),
        email=fields.get("email"),
        client_name=fields.get("client_name"),
        client_surname=fields.get("client_surname"),
        status=int(fields.get("status", 1)),
        pay_type=int(fields.get("pay_type", 1)),
        locale=fields.get("locale", "it"),
        currency=fields.get("currency", "EUR"),
        measure=fields.get("measure", "m"),
        description=fields.get("description"),
        create_date=datetime.utcnow(),
    )

    db.add(order)
    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        error_resp = build_soap_response(
            0, success=False,
            message=f"Order with hash '{order_hash}' already exists",
        )
        return Response(content=error_resp, media_type="text/xml", status_code=409)
    except Exception as e:
        await db.rollback()
        logger.error("Failed to create order: %s", e)
        error_resp = build_soap_response(0, success=False, message="Internal server error")
        return Response(content=error_resp, media_type="text/xml", status_code=500)
    await db.refresh(order)

    # Index in Manticore
    await index_order(
        order_id=order.id,
        name=order.name,
        description=order.description,
        client_name=order.client_name,
        email=order.email,
        status=order.status,
    )

    soap_resp = build_soap_response(order.id, success=True, message="Order created successfully")
    return Response(content=soap_resp, media_type="text/xml", status_code=201)


# ---------------------------------------------------------------------------
# 4. GET /orders/{order_id} — retrieve a single order by ID
# ---------------------------------------------------------------------------

@app.get(
    "/orders/{order_id}",
    response_model=OrderOut,
    tags=["Orders"],
    summary="Get order by ID",
    description="Retrieve a single order with its articles by order ID.",
)
async def get_order(
    order_id: str,
    db: AsyncSession = Depends(get_db),
):
    if not order_id.strip():
        return JSONResponse(
            status_code=422,
            content={"message": "Validation Error", "errors": {"order_id": "Order ID is required"}},
        )
    try:
        order_id_int = int(order_id)
    except (ValueError, TypeError):
        return JSONResponse(
            status_code=422,
            content={"message": "Validation Error", "errors": {"order_id": "Must be a numeric order ID"}},
        )

    result = await db.execute(
        select(Order)
        .options(selectinload(Order.articles))
        .where(Order.id == order_id_int)
    )
    order = result.scalar_one_or_none()
    if order is None:
        return JSONResponse(
            status_code=404,
            content={"message": f"Order {order_id} not found"},
        )
    return order


# ---------------------------------------------------------------------------
# 5. GET /search — full-text search via Manticore
# ---------------------------------------------------------------------------

@app.get(
    "/search",
    response_model=list[SearchResult],
    tags=["Search"],
    summary="Full-text search over orders",
    description="Search orders by name, description, client name, or email using Manticore Search.",
)
async def search(
    q: str = Query(..., description="Search query"),
    limit: str = Query("10", description="Max results"),
):
    errors = {}
    if not q.strip():
        errors["q"] = "Search query is required"
    try:
        limit = int(limit)
    except (ValueError, TypeError):
        errors["limit"] = "Must be a valid integer"
    else:
        if limit < 1 or limit > 100:
            errors["limit"] = "Must be between 1 and 100"
    if errors:
        return JSONResponse(
            status_code=422,
            content={"message": "Validation Error", "errors": errors},
        )

    results = await search_orders(q, limit)
    return [SearchResult(**r) for r in results]
