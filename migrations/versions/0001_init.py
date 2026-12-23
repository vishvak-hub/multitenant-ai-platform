import os

from alembic import op

revision = "0001"
down_revision = None

TENANT = "NULLIF(current_setting('app.tenant_id', true), '')::int"


def upgrade():
    password = os.environ["APP_DB_PASSWORD"].replace("'", "''")
    op.execute(f"CREATE ROLE app_user LOGIN PASSWORD '{password}'")
    op.execute("CREATE TABLE tenants (id serial PRIMARY KEY, name text UNIQUE NOT NULL)")
    op.execute("""CREATE TABLE users (
        id serial PRIMARY KEY, tenant_id int NOT NULL REFERENCES tenants(id),
        email text UNIQUE NOT NULL, password_hash text NOT NULL, role text NOT NULL)""")
    op.execute("""CREATE TABLE records (
        id serial PRIMARY KEY, tenant_id int NOT NULL REFERENCES tenants(id),
        source text NOT NULL, external_id text NOT NULL,
        data jsonb NOT NULL DEFAULT '{}', content_hash text,
        UNIQUE (tenant_id, source, external_id))""")
    for table in ("users", "records"):
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
        op.execute(f"""CREATE POLICY tenant_isolation ON {table}
            USING (tenant_id = {TENANT}) WITH CHECK (tenant_id = {TENANT})""")
    op.execute("""CREATE FUNCTION find_user_for_login(p_email text)
        RETURNS TABLE(id int, tenant_id int, password_hash text, role text)
        LANGUAGE sql SECURITY DEFINER SET search_path = public, pg_temp AS
        $$ SELECT id, tenant_id, password_hash, role FROM users WHERE email = p_email $$""")
    op.execute("REVOKE ALL ON FUNCTION find_user_for_login(text) FROM PUBLIC")
    op.execute("GRANT EXECUTE ON FUNCTION find_user_for_login(text) TO app_user")
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON records TO app_user")
    op.execute("GRANT USAGE ON SEQUENCE records_id_seq TO app_user")


def downgrade():
    op.execute("DROP FUNCTION find_user_for_login(text)")
    op.execute("DROP TABLE records, users, tenants")
    op.execute("DROP ROLE app_user")
