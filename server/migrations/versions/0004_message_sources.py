"""Store message sources separately from the answer text."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade():
    # Старые сообщения получают пустой список источников
    op.add_column("messages", sa.Column(
        "sources", postgresql.JSONB(), nullable=False,
        server_default=sa.text("'[]'::jsonb"),
    ))


def downgrade():
    op.drop_column("messages", "sources")
