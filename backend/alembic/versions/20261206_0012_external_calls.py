"""Persist public API reservations on a managed PostgreSQL database."""

from alembic import op
import sqlalchemy as sa

revision = "20261206_0012"
down_revision = "20261206_0011"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "external_calls",
        sa.Column("provider", sa.String(16), primary_key=True),
        sa.Column("used", sa.Integer(), nullable=False),
        sa.CheckConstraint("used >= 0", name="ck_external_calls_used_nonnegative"),
    )


def downgrade() -> None:
    op.drop_table("external_calls")
