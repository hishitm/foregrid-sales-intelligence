"""Cache tenant RLS context per statement and avoid duplicate org insert policy."""
from alembic import op

revision = "0006_optimize_tenant_rls"
down_revision = "0005_default_runtime_grants"
branch_labels = None
depends_on = None


def upgrade() -> None:
    if op.get_bind().dialect.name != "postgresql":
        return
    op.execute("DROP POLICY IF EXISTS organization_tenant_scope ON public.organizations")
    op.execute("DROP POLICY IF EXISTS organization_read ON public.organizations")
    op.execute("DROP POLICY IF EXISTS organization_update ON public.organizations")
    op.execute("DROP POLICY IF EXISTS organization_delete ON public.organizations")
    op.execute("CREATE POLICY organization_read ON public.organizations FOR SELECT TO foregrid_app USING (id = (SELECT current_setting('app.current_organization_id', true)))")
    op.execute("CREATE POLICY organization_update ON public.organizations FOR UPDATE TO foregrid_app USING (id = (SELECT current_setting('app.current_organization_id', true))) WITH CHECK (id = (SELECT current_setting('app.current_organization_id', true)))")
    op.execute("CREATE POLICY organization_delete ON public.organizations FOR DELETE TO foregrid_app USING (id = (SELECT current_setting('app.current_organization_id', true)))")

    for table in ("datasets", "data_imports", "sales_observations", "model_versions", "forecast_runs"):
        op.execute(f'DROP POLICY IF EXISTS tenant_scope ON public."{table}"')
    op.execute("CREATE POLICY tenant_scope ON public.datasets FOR ALL TO foregrid_app USING (organization_id = (SELECT current_setting('app.current_organization_id', true))) WITH CHECK (organization_id = (SELECT current_setting('app.current_organization_id', true)))")
    for table in ("data_imports", "sales_observations", "model_versions", "forecast_runs"):
        op.execute(f"""
            CREATE POLICY tenant_scope ON public.{table} FOR ALL TO foregrid_app
            USING (EXISTS (SELECT 1 FROM public.datasets d WHERE d.id = {table}.dataset_id
              AND d.organization_id = (SELECT current_setting('app.current_organization_id', true))))
            WITH CHECK (EXISTS (SELECT 1 FROM public.datasets d WHERE d.id = {table}.dataset_id
              AND d.organization_id = (SELECT current_setting('app.current_organization_id', true))))
        """)


def downgrade() -> None:
    # The prior policy form is less efficient; retain the safe optimized policies.
    pass
