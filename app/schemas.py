from datetime import datetime, date
from decimal import Decimal
from typing import Optional

from pydantic import BaseModel, Field


# --- Scrape endpoint ---

class ScrapeResponse(BaseModel):
    price: float
    factory: str
    collection: str
    article: str


# --- Order schemas ---

class OrderArticleOut(BaseModel):
    id: int
    article_id: Optional[int] = None
    amount: float
    price: float
    price_eur: Optional[float] = None
    currency: Optional[str] = None
    measure: Optional[str] = None
    weight: float
    swimming_pool: bool

    class Config:
        from_attributes = True


class OrderOut(BaseModel):
    id: int
    hash: str
    number: Optional[str] = None
    status: int
    email: Optional[str] = None
    client_name: Optional[str] = None
    client_surname: Optional[str] = None
    name: str
    description: Optional[str] = None
    locale: str
    currency: str
    delivery: Optional[float] = None
    create_date: datetime
    update_date: Optional[datetime] = None
    articles: list[OrderArticleOut] = []

    class Config:
        from_attributes = True


# --- Order statistics ---

class PaginationMeta(BaseModel):
    current_page: int
    per_page: int
    total_pages: int
    total_count: int


class OrderStatItem(BaseModel):
    period: str
    order_count: int


class OrderStatsResponse(BaseModel):
    data: list[OrderStatItem]
    pagination: PaginationMeta


# --- SOAP order creation ---

class OrderCreateSOAP(BaseModel):
    """Fields expected from the SOAP XML body."""
    hash: str
    token: str
    name: str
    email: Optional[str] = None
    client_name: Optional[str] = None
    client_surname: Optional[str] = None
    status: int = 1
    pay_type: int = 1
    locale: str = "it"
    currency: str = "EUR"
    measure: str = "m"
    description: Optional[str] = None


# --- Search ---

class SearchRequest(BaseModel):
    query: str
    limit: int = Field(default=10, ge=1, le=100)


class SearchResult(BaseModel):
    id: int
    name: str
    description: Optional[str] = None
    highlight: Optional[str] = None
