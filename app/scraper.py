import httpx
from bs4 import BeautifulSoup


async def scrape_tile_price(factory: str, collection: str, article: str) -> float:
    """Scrape the price in euros from a tile.expert product page."""
    url = f"https://tile.expert/it/tile/{factory}/{collection}/a/{article}"
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        ),
        "Accept-Language": "it-IT,it;q=0.9,en;q=0.8",
    }

    async with httpx.AsyncClient(follow_redirects=True, timeout=30.0) as client:
        resp = await client.get(url, headers=headers)
        resp.raise_for_status()

    soup = BeautifulSoup(resp.text, "lxml")

    # Strategy 1: look for structured data (JSON-LD)
    import json
    for script in soup.find_all("script", {"type": "application/ld+json"}):
        try:
            data = json.loads(script.string)
            if isinstance(data, dict) and data.get("@type") == "Product":
                offers = data.get("offers", {})
                if isinstance(offers, list):
                    offers = offers[0] if offers else {}
                price = offers.get("price")
                if price is not None:
                    return float(price)
        except (json.JSONDecodeError, ValueError, IndexError):
            continue

    # Strategy 2: look for price in meta tags
    meta_price = soup.find("meta", {"property": "product:price:amount"})
    if meta_price and meta_price.get("content"):
        return float(meta_price["content"])

    # Strategy 3: look for price elements in common patterns
    for selector in [
        ".product-price .price",
        ".price-value",
        "[data-price]",
        ".current-price",
        ".product__price",
    ]:
        el = soup.select_one(selector)
        if el:
            text = el.get_text(strip=True)
            price_str = text.replace("€", "").replace(",", ".").strip()
            try:
                return float(price_str)
            except ValueError:
                continue

    # Strategy 4: look for any element with € symbol
    import re
    price_pattern = re.compile(r"(\d+[.,]\d{2})\s*€|€\s*(\d+[.,]\d{2})")
    for el in soup.find_all(string=price_pattern):
        match = price_pattern.search(el)
        if match:
            price_str = (match.group(1) or match.group(2)).replace(",", ".")
            return float(price_str)

    raise ValueError(f"Could not extract price from {url}")
