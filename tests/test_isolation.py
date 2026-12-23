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


def test_ingest_and_skip(client, monkeypatch):
    from uuid import uuid4
    from src.worker import ingest_task

    jobs = []
    monkeypatch.setattr(ingest_task, "delay", lambda *args: jobs.append(args))
    headers = auth(client)
    name = f"{uuid4().hex}.csv"
    files = {"file": (name, b"policy\nRefund in 30 days\n")}
    assert client.post("/documents/ingest", files=files, headers=headers).json()["status"] == "queued"
    ingest_task(*jobs[0])
    assert client.post("/documents/ingest", files=files, headers=headers).json()["status"] == "skipped"
    docs = client.get("/documents", headers=headers).json()
    assert [d["status"] for d in docs if d["filename"] == name] == ["done"]
    token = login(client, "bob@globex.com").json()["access_token"]
    other = client.get("/documents", headers={"Authorization": f"Bearer {token}"}).json()
    assert name not in [d["filename"] for d in other]


def test_rag_is_tenant_filtered(client, monkeypatch):
    from uuid import uuid4
    from src import rag
    from src.worker import ingest_task

    async def fake_llm(question, chunks):
        return rag.Answer(answer="ok", sources=[c["id"] for c in chunks])

    jobs = []
    monkeypatch.setattr(ingest_task, "delay", lambda *args: jobs.append(args))
    monkeypatch.setattr(rag, "ask_llm", fake_llm)
    word = f"zephyr{uuid4().hex}"
    name = f"{word}.csv"
    files = {"file": (name, f"policy\nThe {word} warranty lasts 9 years\n".encode())}
    client.post("/documents/ingest", files=files, headers=auth(client))
    ingest_task(*jobs[0])
    body = {"question": f"How long is the {word} warranty?"}
    mine = client.post("/rag/query", json=body, headers=auth(client)).json()
    assert name in mine["sources"]
    token = login(client, "bob@globex.com").json()["access_token"]
    other = client.post("/rag/query", json=body,
                        headers={"Authorization": f"Bearer {token}"}).json()
    assert name not in other["sources"]
