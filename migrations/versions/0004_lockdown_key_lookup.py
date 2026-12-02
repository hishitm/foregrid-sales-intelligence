"""Allow the server login to assume its RLS role; hide lookup RPC from clients."""
from alembic import op

revision = "0004_key_lookup_grants"
down_revision = "0003_tenant_rls"
branch_labels = None
depends_on = None


def upgrade() -> None:
    if op.get_bind().dialect.name != "postgresql":
        return
    op.execute("GRANT foregrid_app TO CURRENT_USER")
    op.execute("REVOKE ALL ON FUNCTION public.lookup_organization_for_api_key(text) FROM PUBLIC, anon, authenticated")
    op.execute("GRANT EXECUTE ON FUNCTION public.lookup_organization_for_api_key(text) TO foregrid_app")


def downgrade() -> None:
    if op.get_bind().dialect.name != "postgresql":
        return
    op.execute("REVOKE foregrid_app FROM CURRENT_USER")
