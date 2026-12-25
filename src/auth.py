import hashlib
import secrets
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import APIKeyHeader, OAuth2PasswordBearer, OAuth2PasswordRequestForm
from pydantic import BaseModel, Field
from sqlalchemy import text

from src import config
from src.db import SessionLocal

router = APIRouter()
oauth2 = OAuth2PasswordBearer(tokenUrl="auth/token", auto_error=False)
api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)
SET_TENANT = text("SELECT set_config('app.tenant_id', :t, true)")


def digest(key: str) -> str:
    return hashlib.sha256(key.encode()).hexdigest()


@router.post("/auth/token")
async def login(form: OAuth2PasswordRequestForm = Depends()):
    async with SessionLocal() as session:
        query = text("SELECT * FROM find_user_for_login(:email)")
        user = (await session.execute(query, {"email": form.username})).mappings().first()
    if not user or not bcrypt.checkpw(form.password.encode(), user["password_hash"].encode()):
        raise HTTPException(401, "Wrong email or password")
    claims = {
        "sub": str(user["id"]),
        "tenant_id": user["tenant_id"],
        "role": user["role"],
        "exp": datetime.now(timezone.utc) + timedelta(minutes=30),
    }
    token = jwt.encode(claims, config.JWT_SECRET, algorithm="HS256")
    return {"access_token": token, "token_type": "bearer"}


async def current_user(
    token: str | None = Depends(oauth2), api_key: str | None = Depends(api_key_header)
) -> dict:
    if token:
        try:
            return jwt.decode(token, config.JWT_SECRET, algorithms=["HS256"])
        except jwt.PyJWTError:
            raise HTTPException(401, "Invalid or expired token")
    if api_key:
        async with SessionLocal() as session:
            query = text("SELECT * FROM find_api_key(:h)")
            row = (await session.execute(query, {"h": digest(api_key)})).mappings().first()
        if row:
            return {"sub": str(row["user_id"]), "tenant_id": row["tenant_id"], "role": "agent"}
    raise HTTPException(401, "Not authenticated")


async def tenant_session(user: dict = Depends(current_user)):
    async with SessionLocal() as session, session.begin():
        await session.execute(SET_TENANT, {"t": str(user["tenant_id"])})
        yield session


class KeyRequest(BaseModel):
    name: str = Field(min_length=1, max_length=50)


@router.post("/auth/api-keys", status_code=201)
async def create_key(body: KeyRequest, user: dict = Depends(current_user)):
    if user["role"] != "admin":
        raise HTTPException(403, "Admins only")
    key = secrets.token_urlsafe(32)
    async with SessionLocal() as session, session.begin():
        await session.execute(SET_TENANT, {"t": str(user["tenant_id"])})
        key_id = await session.scalar(
            text(
                "INSERT INTO api_keys (tenant_id, user_id, name, key_hash) "
                "VALUES (:t, :u, :n, :h) RETURNING id"
            ),
            {"t": user["tenant_id"], "u": int(user["sub"]), "n": body.name, "h": digest(key)},
        )
    return {"id": key_id, "api_key": key}


@router.delete("/auth/api-keys/{key_id}", status_code=204)
async def revoke_key(key_id: int, user: dict = Depends(current_user)):
    if user["role"] != "admin":
        raise HTTPException(403, "Admins only")
    async with SessionLocal() as session, session.begin():
        await session.execute(SET_TENANT, {"t": str(user["tenant_id"])})
        await session.execute(
            text("UPDATE api_keys SET revoked = true WHERE id = :i"), {"i": key_id}
        )
