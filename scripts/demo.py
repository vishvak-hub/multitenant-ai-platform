import json
import time
from pathlib import Path

import httpx
import jwt

from src.integrations import sign

http = httpx.Client(base_url="http://localhost:8000", timeout=300)


def token(email):
    r = http.post("/auth/token", data={"username": email, "password": "DemoPass123!"})
    r.raise_for_status()
    return r.json()["access_token"]


def call(method, url, who, **kwargs):
    r = http.request(method, url, headers={"Authorization": f"Bearer {TOKENS[who]}"}, **kwargs)
    r.raise_for_status()
    return r.json()


TOKENS = {
    name: token(email)
    for name, email in [
        ("alice", "alice@acme.com"),
        ("bob", "bob@globex.com"),
        ("eval", "eval@evalco.com"),
    ]
}
QUESTION = {"question": "What is the refund window on the Standard plan?"}


def cited_answer():
    r = call("POST", "/rag/query", "eval", json=QUESTION)
    assert "30" in r["answer"] and r["sources"], r["answer"]


def tenant_isolation():
    ids = [x["external_id"] for x in call("GET", "/records", "bob")]
    assert "acme-001" not in ids
    r = call("POST", "/rag/query", "bob", json=QUESTION)
    assert not any(s.startswith("fact_") for s in r["sources"])


def outreach_approval():
    r = call("POST", "/agents/run", "alice", json={"task": "Run outreach"})
    assert r["result"] == {"proposed": 4, "blocked": 1, "failed": 0}, r
    pending = call("GET", "/agents/approvals", "alice")
    first = next(p for p in reversed(pending) if p["action"] == "WRITE_CRM")
    for p in pending:
        decision = "approve" if p["id"] == first["id"] else "reject"
        call("POST", f"/agents/approvals/{p['id']}", "alice", json={"decision": decision})


def repeat_sync():
    call("POST", "/sync/crm", "alice")
    assert call("POST", "/sync/crm", "alice")["changed"] == 0


def signed_webhook():
    claims = jwt.decode(TOKENS["alice"], options={"verify_signature": False})
    tenant, now = claims["tenant_id"], int(time.time())
    body = b'{"id": "demo-webhook", "name": "From webhook"}'
    headers = {"X-Tenant-Id": str(tenant), "X-Timestamp": str(now)}
    good = {**headers, "X-Signature": sign(tenant, now, body)}
    bad = {**headers, "X-Signature": "bad"}
    assert http.post("/webhooks/events", content=body, headers=good).status_code == 202
    assert http.post("/webhooks/events", content=body, headers=bad).status_code == 401


lines = ["| scenario | passed | slowest (s) |", "|---|---|---|"]
for scenario in [cited_answer, tenant_isolation, outreach_approval, repeat_sync, signed_webhook]:
    passed, slowest = 0, 0.0
    for run in range(10):
        start = time.perf_counter()
        try:
            scenario()
            passed += 1
        except Exception as exc:
            print(scenario.__name__, run + 1, "FAILED:", str(exc)[:200])
        slowest = max(slowest, time.perf_counter() - start)
        time.sleep(3)
    lines.append(f"| {scenario.__name__} | {passed}/10 | {slowest:.1f} |")
    print(lines[-1])

Path("docs/07_demo_results.md").write_text("\n".join(lines) + "\n")
print(json.dumps({"saved": "docs/07_demo_results.md"}))
