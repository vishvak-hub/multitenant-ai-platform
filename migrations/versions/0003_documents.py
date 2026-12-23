from alembic import op

revision = "0003"
down_revision = "0002"

TENANT = "NULLIF(current_setting('app.tenant_id', true), '')::int"


def upgrade():
    op.execute("""CREATE TABLE documents (
        id serial PRIMARY KEY, tenant_id int NOT NULL REFERENCES tenants(id),
        filename text NOT NULL, sha256 text NOT NULL, allowed_roles text[] NOT NULL,
        status text NOT NULL, error text, UNIQUE (tenant_id, filename))""")
    op.execute("""CREATE TABLE chunks (
        id serial PRIMARY KEY, tenant_id int NOT NULL REFERENCES tenants(id),
        document_id int NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
        content text NOT NULL, meta jsonb NOT NULL)""")
    for table in ("documents", "chunks"):
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
        op.execute(f"""CREATE POLICY tenant_isolation ON {table}
            USING (tenant_id = {TENANT}) WITH CHECK (tenant_id = {TENANT})""")
        op.execute(f"GRANT SELECT, INSERT, UPDATE, DELETE ON {table} TO app_user")
        op.execute(f"GRANT USAGE ON SEQUENCE {table}_id_seq TO app_user")


def downgrade():
    op.execute("DROP TABLE chunks, documents")
