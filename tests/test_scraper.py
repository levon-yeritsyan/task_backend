"""Tests for the scraper module — uses mocked HTTP responses."""

import pytest
from unittest.mock import AsyncMock, patch, MagicMock

from app.scraper import scrape_tile_price


MOCK_HTML_JSONLD = """
<html>
<head>
<script type="application/ld+json">
{
  "@type": "Product",
  "name": "Test Tile",
  "offers": {
    "@type": "Offer",
    "price": "59.99",
    "priceCurrency": "EUR"
  }
}
</script>
</head>
<body></body>
</html>
"""

MOCK_HTML_META = """
<html>
<head>
<meta property="product:price:amount" content="45.50">
</head>
<body></body>
</html>
"""

MOCK_HTML_EURO_SYMBOL = """
<html>
<body>
<div class="price">29,90 €</div>
</body>
</html>
"""

MOCK_HTML_NO_PRICE = """
<html>
<body><p>No price here</p></body>
</html>
"""


class MockResponse:
    def __init__(self, text, status_code=200):
        self.text = text
        self.status_code = status_code

    def raise_for_status(self):
        if self.status_code >= 400:
            raise Exception(f"HTTP {self.status_code}")


@pytest.mark.asyncio
async def test_scrape_jsonld_price():
    with patch("app.scraper.httpx.AsyncClient") as mock_client_cls:
        mock_client = AsyncMock()
        mock_client.get.return_value = MockResponse(MOCK_HTML_JSONLD)
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=None)
        mock_client_cls.return_value = mock_client

        price = await scrape_tile_price("factory", "collection", "article")
        assert price == 59.99


@pytest.mark.asyncio
async def test_scrape_meta_price():
    with patch("app.scraper.httpx.AsyncClient") as mock_client_cls:
        mock_client = AsyncMock()
        mock_client.get.return_value = MockResponse(MOCK_HTML_META)
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=None)
        mock_client_cls.return_value = mock_client

        price = await scrape_tile_price("f", "c", "a")
        assert price == 45.50


@pytest.mark.asyncio
async def test_scrape_euro_symbol():
    with patch("app.scraper.httpx.AsyncClient") as mock_client_cls:
        mock_client = AsyncMock()
        mock_client.get.return_value = MockResponse(MOCK_HTML_EURO_SYMBOL)
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=None)
        mock_client_cls.return_value = mock_client

        price = await scrape_tile_price("f", "c", "a")
        assert price == 29.90


@pytest.mark.asyncio
async def test_scrape_no_price_raises():
    with patch("app.scraper.httpx.AsyncClient") as mock_client_cls:
        mock_client = AsyncMock()
        mock_client.get.return_value = MockResponse(MOCK_HTML_NO_PRICE)
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=None)
        mock_client_cls.return_value = mock_client

        with pytest.raises(ValueError, match="Could not extract price"):
            await scrape_tile_price("f", "c", "a")
