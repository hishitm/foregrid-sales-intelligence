"""Create initial dataset, import and forecast tables."""
from alembic import op
import sqlalchemy as sa

revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "organizations",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("slug", sa.String(80), nullable=False),
        sa.Column("api_key_hash", sa.String(64), nullable=False),
        sa.Column("api_key_prefix", sa.String(20), nullable=False),
        sa.Column("plan", sa.String(32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_organizations_slug", "organizations", ["slug"], unique=True)
    op.create_index("ix_organizations_api_key_hash", "organizations", ["api_key_hash"], unique=True)
    op.create_table(
        "datasets",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("organization_id", sa.String(36), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("description", sa.Text()),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("column_mapping", sa.JSON()),
    )
    op.create_index("ix_datasets_organization_id", "datasets", ["organization_id"])
    op.create_table(
        "data_imports",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("dataset_id", sa.String(36), sa.ForeignKey("datasets.id", ondelete="CASCADE"), nullable=False),
        sa.Column("original_filename", sa.String(255), nullable=False),
        sa.Column("stored_path", sa.Text(), nullable=False),
        sa.Column("sha256", sa.String(64), nullable=False),
        sa.Column("byte_size", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("mapping_signature", sa.String(64)),
        sa.Column("profile", sa.JSON()),
        sa.Column("error", sa.Text()),
        sa.Column("rows_loaded", sa.Integer(), nullable=False),
        sa.Column("rows_rejected", sa.Integer(), nullable=False),
        sa.Column("period_start", sa.Date()),
        sa.Column("period_end", sa.Date()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_data_imports_dataset_id", "data_imports", ["dataset_id"])
    op.create_index("ix_data_imports_sha256", "data_imports", ["sha256"])
    op.create_table(
        "sales_observations",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("dataset_id", sa.String(36), sa.ForeignKey("datasets.id", ondelete="CASCADE"), nullable=False),
        sa.Column("import_id", sa.String(36), sa.ForeignKey("data_imports.id", ondelete="CASCADE"), nullable=False),
        sa.Column("series_key", sa.String(64), nullable=False),
        sa.Column("event_date", sa.Date(), nullable=False),
        sa.Column("target_value", sa.Numeric(24, 8), nullable=False),
        sa.Column("dimensions", sa.JSON(), nullable=False),
        sa.UniqueConstraint("import_id", "series_key", "event_date", name="uq_observation_import_series_date"),
    )
    op.create_index("ix_observation_dataset_date", "sales_observations", ["dataset_id", "event_date"])
    op.create_index("ix_observation_dataset_series_date", "sales_observations", ["dataset_id", "series_key", "event_date"])
    op.create_table(
        "model_versions",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("dataset_id", sa.String(36), sa.ForeignKey("datasets.id", ondelete="CASCADE"), nullable=False),
        sa.Column("import_id", sa.String(36), sa.ForeignKey("data_imports.id", ondelete="CASCADE"), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("algorithm", sa.String(100), nullable=False),
        sa.Column("artifact_path", sa.Text(), nullable=False),
        sa.Column("feature_spec", sa.JSON(), nullable=False),
        sa.Column("metrics", sa.JSON(), nullable=False),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("dataset_id", "version", name="uq_model_dataset_version"),
    )
    op.create_index("ix_model_versions_dataset_id", "model_versions", ["dataset_id"])
    op.create_index("ix_model_versions_import_id", "model_versions", ["import_id"])
    op.create_table(
        "forecast_runs",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("dataset_id", sa.String(36), sa.ForeignKey("datasets.id", ondelete="CASCADE"), nullable=False),
        sa.Column("import_id", sa.String(36), sa.ForeignKey("data_imports.id", ondelete="CASCADE"), nullable=False),
        sa.Column("algorithm", sa.String(64), nullable=False),
        sa.Column("model_version_id", sa.String(36), sa.ForeignKey("model_versions.id", ondelete="SET NULL")),
        sa.Column("horizon", sa.Integer(), nullable=False),
        sa.Column("metrics", sa.JSON(), nullable=False),
        sa.Column("forecasts", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_forecast_runs_dataset_id", "forecast_runs", ["dataset_id"])
    op.create_index("ix_forecast_runs_import_id", "forecast_runs", ["import_id"])
    op.create_index("ix_forecast_runs_model_version_id", "forecast_runs", ["model_version_id"])


def downgrade() -> None:
    op.drop_index("ix_forecast_runs_model_version_id", table_name="forecast_runs")
    op.drop_index("ix_forecast_runs_import_id", table_name="forecast_runs")
    op.drop_index("ix_forecast_runs_dataset_id", table_name="forecast_runs")
    op.drop_table("forecast_runs")
    op.drop_index("ix_model_versions_import_id", table_name="model_versions")
    op.drop_index("ix_model_versions_dataset_id", table_name="model_versions")
    op.drop_table("model_versions")
    op.drop_index("ix_observation_dataset_series_date", table_name="sales_observations")
    op.drop_index("ix_observation_dataset_date", table_name="sales_observations")
    op.drop_table("sales_observations")
    op.drop_index("ix_data_imports_sha256", table_name="data_imports")
    op.drop_index("ix_data_imports_dataset_id", table_name="data_imports")
    op.drop_table("data_imports")
    op.drop_table("datasets")
    op.drop_index("ix_organizations_api_key_hash", table_name="organizations")
    op.drop_index("ix_organizations_slug", table_name="organizations")
    op.drop_table("organizations")
