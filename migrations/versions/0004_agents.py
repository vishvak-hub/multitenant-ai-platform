from alembic import op

revision = "0004"
down_revision = "0003"

TENANT = "NULLIF(current_setting('app.tenant_id', true), '')::int"


def upgrade():
    op.execute("""CREATE TABLE pending_actions (
        id serial PRIMARY KEY, tenant_id int NOT NULL REFERENCES tenants(id),
        action text NOT NULL, payload jsonb NOT NULL,
        status text NOT NULL DEFAULT 'pending', decided_by int)""")
    op.execute("""CREATE TABLE audit_log (
        id serial PRIMARY KEY, tenant_id int NOT NULL REFERENCES tenants(id),
        user_id int NOT NULL, event text NOT NULL, detail text NOT NULL,
        created_at timestamptz NOT NULL DEFAULT now())""")
    for table, rights in (("pending_actions", "SELECT, INSERT, UPDATE"),
                          ("audit_log", "SELECT, INSERT")):
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
        op.execute(f"""CREATE POLICY tenant_isolation ON {table}
            USING (tenant_id = {TENANT}) WITH CHECK (tenant_id = {TENANT})""")
        op.execute(f"GRANT {rights} ON {table} TO app_user")
        op.execute(f"GRANT USAGE ON SEQUENCE {table}_id_seq TO app_user")


def downgrade():
    op.execute("DROP TABLE pending_actions, audit_log")
