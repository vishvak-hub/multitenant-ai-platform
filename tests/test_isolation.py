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
    ids = {r["external_id"] for r in rows}; assert expected in ids; assert not ids & ({"acme-001", "globex-001"} - {expected})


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



import time

from src.integrations import sign


def auth(client):
    token = login(client, "alice@acme.com").json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_sync_is_idempotent(client):
    headers = auth(client)
    client.post("/sync/crm", headers=headers)
    second = client.post("/sync/crm", headers=headers).json()
    assert second == {"changed": 0, "failed": 1}


@pytest.mark.parametrize("valid,status", [(True, 202), (False, 401)])
def test_webhook_signature(client, valid, status):
    tenant_id = 1
    body = b'{"id": "w-1", "name": "From webhook"}'
    now = int(time.time())
    headers = {"X-Tenant-Id": str(tenant_id), "X-Timestamp": str(now),
               "X-Signature": sign(tenant_id, now, body) if valid else "bad"}
    assert client.post("/webhooks/events", content=body, headers=headers).status_code == status
