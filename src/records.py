from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import delete, select

from src.agents import scoped
from src.auth import current_user
from src.models import Record
from src.sync import upsert

router = APIRouter(prefix="/records")


@router.get("")
async def list_records(
    offset: int = Query(0, ge=0), limit: int = Query(100, ge=1, le=100), user=Depends(current_user)
):
    async with scoped(user["tenant_id"]) as session:
        query = select(Record).order_by(Record.id).offset(offset).limit(limit)
        rows = (await session.execute(query)).scalars().all()
    return [{"external_id": r.external_id, "data": r.data} for r in rows]


@router.put("/{external_id}")
async def save_record(external_id: str, data: dict, user=Depends(current_user)):
    async with scoped(user["tenant_id"]) as session:
        return await upsert(session, user["tenant_id"], [{**data, "id": external_id}], "manual")


@router.delete("/{external_id}", status_code=204)
async def delete_record(external_id: str, user=Depends(current_user)):
    if user["role"] != "admin":
        raise HTTPException(403, "Admins only")
    async with scoped(user["tenant_id"]) as session:
        result = await session.execute(
            delete(Record).where(Record.source == "manual", Record.external_id == external_id)
        )
        if not result.rowcount:
            raise HTTPException(404, "Not found")
