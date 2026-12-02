"""Create the restricted PostgreSQL runtime role and tenant RLS policies."""
from alembic import op
import sqlalchemy as sa

revision = "0003_tenant_rls"
down_revision = "0002_rate_limits"
branch_labels = None
depends_on = None


def upgrade() -> None:
    if op.get_bind().dialect.name != "postgresql":
        return

    op.execute("CREATE ROLE foregrid_app NOLOGIN NOBYPASSRLS")
    op.execute("GRANT USAGE ON SCHEMA public TO foregrid_app")
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO foregrid_app")
    op.execute("GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO foregrid_app")
    op.execute("ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO foregrid_app")
    op.execute("ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT USAGE, SELECT ON SEQUENCES TO foregrid_app")

    for table in (
        "organizations", "datasets", "data_imports", "sales_observations",
        "model_versions", "forecast_runs",
    ):
        op.execute(sa.text(f'ALTER TABLE public."{table}" ENABLE ROW LEVEL SECURITY'))
        op.execute(sa.text(f'ALTER TABLE public."{table}" FORCE ROW LEVEL SECURITY'))

    op.execute("ALTER TABLE public.rate_limit_buckets ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE public.rate_limit_buckets FORCE ROW LEVEL SECURITY")

    op.execute("""
        CREATE POLICY organization_signup ON public.organizations
        FOR INSERT TO foregrid_app WITH CHECK (true)
    """)
    op.execute("""
        CREATE POLICY organization_read ON public.organizations
        FOR SELECT TO foregrid_app
        USING (id = (SELECT current_setting('app.current_organization_id', true)))
    """)
    op.execute("""
        CREATE POLICY organization_update ON public.organizations
        FOR UPDATE TO foregrid_app
        USING (id = (SELECT current_setting('app.current_organization_id', true)))
        WITH CHECK (id = (SELECT current_setting('app.current_organization_id', true)))
    """)
    op.execute("""
        CREATE POLICY organization_delete ON public.organizations
        FOR DELETE TO foregrid_app
        USING (id = (SELECT current_setting('app.current_organization_id', true)))
    """)

    for table in ("datasets",):
        op.execute(sa.text(f"""
            CREATE POLICY tenant_scope ON public.{table}
            FOR ALL TO foregrid_app
            USING (organization_id = (SELECT current_setting('app.current_organization_id', true)))
            WITH CHECK (organization_id = (SELECT current_setting('app.current_organization_id', true)))
        """))

    for table in ("data_imports", "sales_observations", "model_versions", "forecast_runs"):
        op.execute(sa.text(f"""
            CREATE POLICY tenant_scope ON public.{table}
            FOR ALL TO foregrid_app
            USING (EXISTS (
                SELECT 1 FROM public.datasets d
                WHERE d.id = {table}.dataset_id
                  AND d.organization_id = (SELECT current_setting('app.current_organization_id', true))
            ))
            WITH CHECK (EXISTS (
                SELECT 1 FROM public.datasets d
                WHERE d.id = {table}.dataset_id
                  AND d.organization_id = (SELECT current_setting('app.current_organization_id', true))
            ))
        """))

    op.execute("""
        CREATE POLICY signup_rate_limit_write ON public.rate_limit_buckets
        FOR ALL TO foregrid_app USING (true) WITH CHECK (true)
    """)

    op.execute("""
        CREATE FUNCTION public.lookup_organization_for_api_key(key_hash text)
        RETURNS text LANGUAGE sql STABLE SECURITY DEFINER
        SET search_path = '' AS $$
            SELECT o.id FROM public.organizations AS o WHERE o.api_key_hash = key_hash
        $$
    """)
    op.execute("REVOKE ALL ON FUNCTION public.lookup_organization_for_api_key(text) FROM PUBLIC")
    op.execute("GRANT EXECUTE ON FUNCTION public.lookup_organization_for_api_key(text) TO foregrid_app")


def downgrade() -> None:
    if op.get_bind().dialect.name != "postgresql":
        return
    op.execute("DROP FUNCTION IF EXISTS public.lookup_organization_for_api_key(text)")
    for table in ("organizations", "datasets", "data_imports", "sales_observations", "model_versions", "forecast_runs", "rate_limit_buckets"):
        op.execute(sa.text(f'DROP POLICY IF EXISTS tenant_scope ON public."{table}"'))
        op.execute(sa.text(f'DROP POLICY IF EXISTS organization_signup ON public."{table}"'))
        op.execute(sa.text(f'DROP POLICY IF EXISTS organization_read ON public."{table}"'))
        op.execute(sa.text(f'DROP POLICY IF EXISTS organization_update ON public."{table}"'))
        op.execute(sa.text(f'DROP POLICY IF EXISTS organization_delete ON public."{table}"'))
        op.execute(sa.text(f'DROP POLICY IF EXISTS organization_tenant_scope ON public."{table}"'))
        op.execute(sa.text(f'DROP POLICY IF EXISTS signup_rate_limit_write ON public."{table}"'))
        op.execute(sa.text(f'ALTER TABLE public."{table}" NO FORCE ROW LEVEL SECURITY'))
        op.execute(sa.text(f'ALTER TABLE public."{table}" DISABLE ROW LEVEL SECURITY'))
    op.execute("DROP ROLE IF EXISTS foregrid_app")
