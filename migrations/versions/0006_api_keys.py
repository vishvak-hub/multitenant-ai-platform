from alembic import op

revision = "0006"
down_revision = "0005"

TENANT = "NULLIF(current_setting('app.tenant_id', true), '')::int"


def upgrade():
    op.execute("""CREATE TABLE api_keys (
        id serial PRIMARY KEY, tenant_id int NOT NULL REFERENCES tenants(id),
        user_id int NOT NULL REFERENCES users(id), name text NOT NULL,
        key_hash text UNIQUE NOT NULL, revoked boolean NOT NULL DEFAULT false)""")
    op.execute("ALTER TABLE api_keys ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE api_keys FORCE ROW LEVEL SECURITY")
    op.execute(f"""CREATE POLICY tenant_isolation ON api_keys
        USING (tenant_id = {TENANT}) WITH CHECK (tenant_id = {TENANT})""")
    op.execute("""CREATE FUNCTION find_api_key(p_hash text)
        RETURNS TABLE(user_id int, tenant_id int)
        LANGUAGE sql SECURITY DEFINER SET search_path = public, pg_temp AS
        $$ SELECT user_id, tenant_id FROM api_keys WHERE key_hash = p_hash AND NOT revoked $$""")
    op.execute("REVOKE ALL ON FUNCTION find_api_key(text) FROM PUBLIC")
    op.execute("GRANT EXECUTE ON FUNCTION find_api_key(text) TO app_user")
    op.execute("GRANT SELECT, INSERT, UPDATE ON api_keys TO app_user")
    op.execute("GRANT USAGE ON SEQUENCE api_keys_id_seq TO app_user")


def downgrade():
    op.execute("DROP FUNCTION find_api_key(text)")
    op.execute("DROP TABLE api_keys")
