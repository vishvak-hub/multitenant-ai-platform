from alembic import op

revision = "0002"
down_revision = "0001"

TENANT = "NULLIF(current_setting('app.tenant_id', true), '')::int"


def upgrade():
    op.execute("""CREATE TABLE dead_letters (
        id serial PRIMARY KEY, tenant_id int NOT NULL REFERENCES tenants(id),
        source text NOT NULL, payload jsonb NOT NULL, error text NOT NULL,
        created_at timestamptz NOT NULL DEFAULT now(),
        UNIQUE (tenant_id, source, payload))""")
    op.execute("ALTER TABLE dead_letters ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE dead_letters FORCE ROW LEVEL SECURITY")
    op.execute(f"""CREATE POLICY tenant_isolation ON dead_letters
        USING (tenant_id = {TENANT}) WITH CHECK (tenant_id = {TENANT})""")
    op.execute("GRANT SELECT, INSERT ON dead_letters TO app_user")
    op.execute("GRANT USAGE ON SEQUENCE dead_letters_id_seq TO app_user")


def downgrade():
    op.execute("DROP TABLE dead_letters")
