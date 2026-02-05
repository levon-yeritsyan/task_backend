"""Integration tests for API endpoints — require running DB and Manticore.

These tests are designed to run inside the Docker container via `make test`.
For unit tests that don't need infrastructure, see test_soap.py and test_scraper.py.
"""

import pytest
from httpx import AsyncClient, ASGITransport


@pytest.fixture
async def client():
    # Lazy import to avoid import errors when DB is not available
    from app.main import app
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        yield c


@pytest.mark.asyncio
async def test_get_order_not_found(client):
    resp = await client.get("/orders/99999")
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_get_order_exists(client):
    resp = await client.get("/orders/1")
    if resp.status_code == 200:
        data = resp.json()
        assert "id" in data
        assert "name" in data
        assert "articles" in data
        assert data["id"] == 1


@pytest.mark.asyncio
async def test_order_stats_default(client):
    resp = await client.get("/orders/stats")
    assert resp.status_code == 200
    data = resp.json()
    assert "data" in data
    assert "pagination" in data
    pagination = data["pagination"]
    assert "current_page" in pagination
    assert "per_page" in pagination
    assert "total_pages" in pagination
    assert "total_count" in pagination


@pytest.mark.asyncio
async def test_order_stats_group_by_day(client):
    resp = await client.get("/orders/stats?group_by=day&page=1&per_page=5")
    assert resp.status_code == 200
    data = resp.json()
    for item in data["data"]:
        # Day format: YYYY-MM-DD
        assert len(item["period"]) == 10


@pytest.mark.asyncio
async def test_order_stats_group_by_year(client):
    resp = await client.get("/orders/stats?group_by=year")
    assert resp.status_code == 200
    data = resp.json()
    for item in data["data"]:
        # Year format: YYYY
        assert len(item["period"]) == 4


@pytest.mark.asyncio
async def test_order_stats_invalid_group_by(client):
    resp = await client.get("/orders/stats?group_by=invalid")
    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_soap_create_order(client):
    soap_body = """<?xml version="1.0" encoding="UTF-8"?>
    <soapenv:Envelope xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
                      xmlns:ord="http://tile.expert/orders">
      <soapenv:Body>
        <ord:CreateOrder>
          <ord:hash>testintegration12345678901234ff</ord:hash>
          <ord:token>integrationtoken</ord:token>
          <ord:name>Integration Test Order</ord:name>
          <ord:email>integration@test.com</ord:email>
          <ord:client_name>Tester</ord:client_name>
          <ord:pay_type>1</ord:pay_type>
          <ord:locale>it</ord:locale>
        </ord:CreateOrder>
      </soapenv:Body>
    </soapenv:Envelope>"""

    resp = await client.post(
        "/soap/orders",
        content=soap_body,
        headers={"Content-Type": "text/xml"},
    )
    assert resp.status_code == 201
    assert "<ord:success>true</ord:success>" in resp.text


@pytest.mark.asyncio
async def test_soap_wrong_content_type(client):
    resp = await client.post(
        "/soap/orders",
        content="not xml",
        headers={"Content-Type": "application/json"},
    )
    assert resp.status_code == 415


@pytest.mark.asyncio
async def test_scrape_missing_params(client):
    resp = await client.get("/scrape")
    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_search_endpoint(client):
    resp = await client.get("/search?q=test")
    # Should return 200 even if no results
    assert resp.status_code == 200
    assert isinstance(resp.json(), list)


@pytest.mark.asyncio
async def test_openapi_docs(client):
    resp = await client.get("/openapi.json")
    assert resp.status_code == 200
    data = resp.json()
    assert "paths" in data
    assert "/scrape" in data["paths"]
    assert "/orders/stats" in data["paths"]
    assert "/soap/orders" in data["paths"]
    assert "/search" in data["paths"]
