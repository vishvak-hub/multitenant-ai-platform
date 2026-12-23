from alembic import op

revision = "0005"
down_revision = "0004"


def upgrade():
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")
    op.execute("ALTER TABLE chunks ADD COLUMN embedding vector(384)")
    op.execute(
        "CREATE INDEX ix_chunks_embedding ON chunks " "USING hnsw (embedding vector_cosine_ops)"
    )
    op.execute("CREATE INDEX ix_chunks_tenant_doc ON chunks (tenant_id, document_id)")
    op.execute("CREATE INDEX ix_audit_user ON audit_log (user_id, event, created_at)")
    op.execute("CREATE INDEX ix_pending ON pending_actions (tenant_id, status)")
    op.execute("CREATE INDEX ix_records_data ON records USING gin (data)")


def downgrade():
    op.execute("DROP INDEX ix_chunks_tenant_doc, ix_audit_user, ix_pending, ix_records_data")
    op.execute("ALTER TABLE chunks DROP COLUMN embedding")
