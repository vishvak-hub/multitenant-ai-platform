import secrets
import time

import httpx
from fastapi import APIRouter, Depends, HTTPException
from pymongo import AsyncMongoClient

from src import config
from src.agents import scoped
from src.auth import current_user
from src.sync import upsert

router = APIRouter()
TICKETS = [{"id": f"z-{i}", "subject": f"Ticket {i}"} for i in range(1, 6)]


def provider(request):
    """Mock Zendesk: the first access token is already expired."""
    if request.url.path == "/oauth/token":
        refresh = b"grant_type=refresh_token" in request.content
        return httpx.Response(
            200,
            json={
                "access_token": "good-token" if refresh else "expired-token",
                "refresh_token": "mock-refresh",
            },
        )
    if request.headers.get("Authorization") != "Bearer good-token":
        return httpx.Response(401)
    offset = int(request.url.params["offset"])
    limit = int(request.url.params["limit"])
    return httpx.Response(200, json={"tickets": TICKETS[offset : offset + limit]})


def client():
    return httpx.AsyncClient(
        transport=httpx.MockTransport(provider), base_url="https://zendesk.mock"
    )


@router.get("/connect/zendesk")
async def connect(user=Depends(current_user)):
    if user["role"] != "admin":
        raise HTTPException(403, "Admins only")
    state = secrets.token_urlsafe(24)
    async with AsyncMongoClient(config.MONGO_URL) as mongo:
        await mongo.platform.oauth_states.insert_one(
            {"_id": state, "tenant_id": user["tenant_id"], "created": time.time()}
        )
    return {"authorize_url": f"/oauth/callback?code=mock-code&state={state}"}


@router.get("/oauth/callback")
async def callback(code: str, state: str):
    async with AsyncMongoClient(config.MONGO_URL) as mongo:
        saved = await mongo.platform.oauth_states.find_one_and_delete({"_id": state})
        if not saved or time.time() - saved["created"] > 600:
            raise HTTPException(400, "Invalid or expired state")
        async with client() as http:
            response = await http.post(
                "/oauth/token", data={"grant_type": "authorization_code", "code": code}
            )
        response.raise_for_status()
        await mongo.platform.tokens.replace_one(
            {"tenant_id": saved["tenant_id"]},
            {"tenant_id": saved["tenant_id"], **response.json()},
            upsert=True,
        )
    return {"status": "connected"}


@router.post("/sync/zendesk")
async def sync_zendesk(user=Depends(current_user)):
    tenant = user["tenant_id"]
    async with AsyncMongoClient(config.MONGO_URL) as mongo, client() as http:
        token = await mongo.platform.tokens.find_one({"tenant_id": tenant})
        if not token:
            raise HTTPException(409, "Connect Zendesk first")
        items, offset, refreshed = [], 0, False
        while True:
            response = await http.get(
                "/tickets",
                params={"offset": offset, "limit": 2},
                headers={"Authorization": f"Bearer {token['access_token']}"},
            )
            if response.status_code == 401 and not refreshed:
                new = (
                    await http.post(
                        "/oauth/token",
                        data={
                            "grant_type": "refresh_token",
                            "refresh_token": token["refresh_token"],
                        },
                    )
                ).json()
                await mongo.platform.tokens.update_one({"tenant_id": tenant}, {"$set": new})
                token.update(new)
                refreshed = True
                continue
            response.raise_for_status()
            page = response.json()["tickets"]
            if not page:
                break
            items += page
            offset += len(page)
        for item in items:
            await mongo.platform.raw_tickets.replace_one(
                {"tenant_id": tenant, "id": item["id"]}, {"tenant_id": tenant, **item}, upsert=True
            )
    async with scoped(tenant) as session:
        return await upsert(session, tenant, items, "zendesk_mock")
