import asyncio

import asyncpg
import pytest
from fastapi.testclient import TestClient

from src import config
from src.main import app


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def login(client, email, password="DemoPass123!"):
    return client.post("/auth/token", data={"username": email, "password": password})


@pytest.mark.parametrize("email,expected", [("alice@acme.com", "acme-001"),
                                            ("bob@globex.com", "globex-001")])
def test_tenant_sees_only_own_records(client, email, expected):
    token = login(client, email).json()["access_token"]
    rows = client.get("/records", headers={"Authorization": f"Bearer {token}"}).json()
    assert [r["external_id"] for r in rows] == [expected]


def test_no_token(client):
    assert client.get("/records").status_code == 401


def test_wrong_password(client):
    assert login(client, "alice@acme.com", "nope").status_code == 401


def test_rls_hides_rows_without_tenant():
    async def count():
        conn = await asyncpg.connect(config.APP_DATABASE_URL.replace("+asyncpg", ""))
        try:
            return await conn.fetchval("SELECT count(*) FROM records")
        finally:
            await conn.close()

    assert asyncio.run(count()) == 0
