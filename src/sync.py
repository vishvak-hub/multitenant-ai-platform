import hashlib
import json

from sqlalchemy import text

UPSERT = text("""
    INSERT INTO records (tenant_id, source, external_id, data, content_hash)
    VALUES (:t, :source, :x, CAST(:d AS jsonb), :h)
    ON CONFLICT (tenant_id, source, external_id)
    DO UPDATE SET data = EXCLUDED.data, content_hash = EXCLUDED.content_hash
    WHERE records.content_hash IS DISTINCT FROM EXCLUDED.content_hash
""")

DEAD_LETTER = text("""
    INSERT INTO dead_letters (tenant_id, source, payload, error)
    VALUES (:t, :source, CAST(:d AS jsonb), 'missing id')
    ON CONFLICT DO NOTHING
""")


async def upsert(session, tenant_id, items, source="hubspot_mock"):
    changed = failed = 0
    for item in items:
        payload = json.dumps(item, sort_keys=True)
        if not isinstance(item, dict) or not item.get("id"):
            await session.execute(DEAD_LETTER, {"t": tenant_id, "d": payload, "source": source})
            failed += 1
            continue
        digest = hashlib.sha256(payload.encode()).hexdigest()
        result = await session.execute(
            UPSERT,
            {"t": tenant_id, "x": str(item["id"]), "d": payload, "h": digest, "source": source},
        )
        changed += result.rowcount
    return {"changed": changed, "failed": failed}
