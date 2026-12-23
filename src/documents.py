import hashlib
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy import text

from src.auth import current_user, tenant_session
from src.db import SessionLocal
from src.worker import ingest_task

router = APIRouter(prefix="/documents")


@router.post("/ingest", status_code=202)
async def upload(
    file: UploadFile = File(), roles: str = Form("admin,agent"), user=Depends(current_user)
):
    if user["role"] != "admin":
        raise HTTPException(403, "Admins only")
    data = await file.read()
    if len(data) > 10_000_000:
        raise HTTPException(413, "File too large")
    tenant, name = user["tenant_id"], Path(file.filename).name
    sha = hashlib.sha256(data).hexdigest()
    allowed = sorted(r.strip() for r in roles.split(","))
    async with SessionLocal() as session, session.begin():
        await session.execute(
            text("SELECT set_config('app.tenant_id', :t, true)"), {"t": str(tenant)}
        )
        old = (
            await session.execute(
                text(
                    "SELECT id, sha256, allowed_roles, status FROM documents " "WHERE filename = :f"
                ),
                {"f": name},
            )
        ).first()
        if old and (old.sha256, old.allowed_roles, old.status) == (sha, allowed, "done"):
            return {"id": old.id, "status": "skipped"}
        doc_id = await session.scalar(
            text(
                "INSERT INTO documents (tenant_id, filename, sha256, allowed_roles, status) "
                "VALUES (:t, :f, :s, :r, 'queued') ON CONFLICT (tenant_id, filename) "
                "DO UPDATE SET sha256 = :s, allowed_roles = :r, status = 'queued', "
                "error = NULL RETURNING id"
            ),
            {"t": tenant, "f": name, "s": sha, "r": allowed},
        )
    path = Path("data") / str(tenant) / f"{sha}{Path(name).suffix.lower()}"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    ingest_task.delay(tenant, doc_id, sha, str(path))
    return {"id": doc_id, "status": "queued"}


@router.get("")
async def list_documents(user=Depends(current_user), session=Depends(tenant_session)):
    rows = await session.execute(
        text(
            "SELECT id, filename, status, error FROM documents "
            "WHERE :role = ANY(allowed_roles) ORDER BY id"
        ),
        {"role": user["role"]},
    )
    return [dict(r) for r in rows.mappings()]
