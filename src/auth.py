from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from sqlalchemy import text

from src import config
from src.db import SessionLocal

router = APIRouter()
oauth2 = OAuth2PasswordBearer(tokenUrl="auth/token")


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


def current_user(token: str = Depends(oauth2)) -> dict:
    try:
        return jwt.decode(token, config.JWT_SECRET, algorithms=["HS256"])
    except jwt.PyJWTError:
        raise HTTPException(401, "Invalid or expired token")


async def tenant_session(user: dict = Depends(current_user)):
    async with SessionLocal() as session, session.begin():
        await session.execute(
            text("SELECT set_config('app.tenant_id', :t, true)"), {"t": str(user["tenant_id"])}
        )
        yield session
