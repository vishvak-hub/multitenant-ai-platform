import hashlib
import hmac
import json
import time

from fastapi import APIRouter, BackgroundTasks, Depends, Header, HTTPException, Request
from sqlalchemy import text

from src import config
from src.auth import current_user, tenant_session
from src.connectors.client import fetch_contacts
from src.connectors.mock_crm import build_transport
from src.db import SessionLocal
from src.sync import upsert

router = APIRouter()


@router.post("/sync/crm")
async def sync_crm(user=Depends(current_user),
                   session=Depends(tenant_session, scope="function")):
    items = await fetch_contacts(build_transport())
    return await upsert(session, user["tenant_id"], items)


def sign(tenant_id: int, timestamp: int, body: bytes) -> str:
    key = hmac.new(config.WEBHOOK_SECRET.encode(), str(tenant_id).encode(), hashlib.sha256)
    return hmac.new(key.digest(), f"{timestamp}.".encode() + body, hashlib.sha256).hexdigest()


async def process_event(tenant_id: int, item: dict):
    async with SessionLocal() as session, session.begin():
        await session.execute(
            text("SELECT set_config('app.tenant_id', :t, true)"), {"t": str(tenant_id)})
        await upsert(session, tenant_id, [item])


@router.post("/webhooks/events", status_code=202)
async def webhook(request: Request, tasks: BackgroundTasks,
                  x_tenant_id: int = Header(), x_timestamp: int = Header(),
                  x_signature: str = Header()):
    body = await request.body()
    expected = sign(x_tenant_id, x_timestamp, body)
    fresh = abs(time.time() - x_timestamp) <= 300
    if not config.WEBHOOK_SECRET or not fresh or not hmac.compare_digest(
            expected.encode(), x_signature.encode()):
        raise HTTPException(401, "Invalid signature")
    try:
        item = json.loads(body)
    except ValueError:
        raise HTTPException(400, "Body is not JSON")
    tasks.add_task(process_event, x_tenant_id, item)
    return {"accepted": True}
