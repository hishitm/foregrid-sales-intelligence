"""Add durable job records, a restricted worker role, and private object storage."""
from alembic import op
import sqlalchemy as sa

revision = "0007_storage_and_jobs"
down_revision = "0006_optimize_tenant_rls"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "background_jobs",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("organization_id", sa.String(36), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("dataset_id", sa.String(36), sa.ForeignKey("datasets.id", ondelete="CASCADE"), nullable=False),
        sa.Column("import_id", sa.String(36), sa.ForeignKey("data_imports.id", ondelete="CASCADE")),
        sa.Column("job_type", sa.String(32), nullable=False),
        sa.Column("status", sa.String(20), nullable=False, server_default="queued"),
        sa.Column("payload", sa.JSON(), nullable=False),
        sa.Column("result", sa.JSON()),
        sa.Column("error", sa.Text()),
        sa.Column("attempts", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("max_attempts", sa.Integer(), nullable=False, server_default="3"),
        sa.Column("available_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("lease_expires_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_background_jobs_claim", "background_jobs", ["status", "available_at", "created_at"])
    op.create_index("ix_background_jobs_organization_created", "background_jobs", ["organization_id", "created_at"])

    if op.get_bind().dialect.name == "postgresql":
        op.execute("CREATE ROLE foregrid_worker NOLOGIN NOBYPASSRLS")
        op.execute("GRANT foregrid_worker TO CURRENT_USER")
        op.execute("GRANT USAGE ON SCHEMA public TO foregrid_worker")
        op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON public.background_jobs TO foregrid_app, foregrid_worker")
        op.execute("ALTER TABLE public.background_jobs ENABLE ROW LEVEL SECURITY")
        op.execute("ALTER TABLE public.background_jobs FORCE ROW LEVEL SECURITY")
        op.execute("""
            CREATE POLICY tenant_scope ON public.background_jobs FOR ALL TO foregrid_app
            USING (organization_id = (SELECT current_setting('app.current_organization_id', true)))
            WITH CHECK (organization_id = (SELECT current_setting('app.current_organization_id', true)))
        """)
        op.execute("""
            CREATE POLICY worker_queue_access ON public.background_jobs FOR ALL TO foregrid_worker
            USING (true) WITH CHECK (true)
        """)
        op.execute("""
            INSERT INTO storage.buckets(id, name, public, file_size_limit, allowed_mime_types)
            VALUES ('foregrid-private', 'foregrid-private', false, 104857600,
                    ARRAY['text/csv','application/vnd.apache.parquet','application/octet-stream'])
            ON CONFLICT (id) DO UPDATE SET public = false, file_size_limit = 104857600,
                allowed_mime_types = EXCLUDED.allowed_mime_types
        """)


def downgrade() -> None:
    if op.get_bind().dialect.name == "postgresql":
        op.execute("DROP POLICY IF EXISTS tenant_scope ON public.background_jobs")
        op.execute("DROP POLICY IF EXISTS worker_queue_access ON public.background_jobs")
        op.execute("ALTER TABLE public.background_jobs DISABLE ROW LEVEL SECURITY")
        op.execute("DROP ROLE IF EXISTS foregrid_worker")
    op.drop_index("ix_background_jobs_organization_created", table_name="background_jobs")
    op.drop_index("ix_background_jobs_claim", table_name="background_jobs")
    op.drop_table("background_jobs")
