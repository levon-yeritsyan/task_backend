import httpx
import logging

from app.config import settings

logger = logging.getLogger(__name__)

MANTICORE_URL = f"http://{settings.manticore_host}:{settings.manticore_port}"


async def ensure_index():
    """Create the orders index in Manticore if it doesn't exist."""
    payload = {
        "type": "rt",
        "settings": {},
        "columns": {
            "order_id": {"type": "integer"},
            "name": {"type": "text"},
            "description": {"type": "text"},
            "client_name": {"type": "text"},
            "email": {"type": "text"},
            "status": {"type": "integer"},
        },
    }
    async with httpx.AsyncClient() as client:
        try:
            resp = await client.post(
                f"{MANTICORE_URL}/cli",
                data=f"CREATE TABLE IF NOT EXISTS orders_idx(order_id integer, name text, description text, client_name text, email text, status integer)",
                headers={"Content-Type": "text/plain"},
            )
            logger.info("Manticore index creation: %s", resp.text)
        except Exception as e:
            logger.warning("Could not create Manticore index: %s", e)


async def index_order(order_id: int, name: str, description: str | None,
                      client_name: str | None, email: str | None, status: int):
    """Insert or replace an order document in the Manticore index."""
    doc = {
        "index": "orders_idx",
        "id": order_id,
        "doc": {
            "order_id": order_id,
            "name": name or "",
            "description": description or "",
            "client_name": client_name or "",
            "email": email or "",
            "status": status,
        },
    }
    async with httpx.AsyncClient() as client:
        try:
            resp = await client.post(
                f"{MANTICORE_URL}/replace",
                json=doc,
            )
            logger.info("Manticore index doc %d: %s", order_id, resp.text)
        except Exception as e:
            logger.warning("Could not index order %d: %s", order_id, e)


async def search_orders(query: str, limit: int = 10) -> list[dict]:
    """Full-text search over the orders index."""
    payload = {
        "index": "orders_idx",
        "query": {
            "match": {
                "*": query,
            },
        },
        "limit": limit,
        "highlight": {
            "fields": ["name", "description"],
        },
    }
    async with httpx.AsyncClient() as client:
        try:
            resp = await client.post(
                f"{MANTICORE_URL}/search",
                json=payload,
            )
            data = resp.json()
            results = []
            for hit in data.get("hits", {}).get("hits", []):
                source = hit.get("_source", {})
                highlight = hit.get("highlight", {})
                highlight_text = " ... ".join(
                    v for vals in highlight.values() for v in (vals if isinstance(vals, list) else [vals])
                )
                results.append({
                    "id": source.get("order_id", hit.get("_id")),
                    "name": source.get("name", ""),
                    "description": source.get("description", ""),
                    "highlight": highlight_text or None,
                })
            return results
        except Exception as e:
            logger.warning("Manticore search failed: %s", e)
            return []
