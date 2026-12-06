"""Fit the current possible-world and expression prompt versions in PostgreSQL."""

from alembic import op
import sqlalchemy as sa

revision = "20261206_0013"
down_revision = "20261206_0012"
branch_labels = None
depends_on = None


def upgrade() -> None:
    for table in ("hypothesis_runs", "expression_checks"):
        with op.batch_alter_table(table) as batch:
            batch.alter_column(
                "prompt_version", existing_type=sa.String(32), type_=sa.String(64),
                existing_nullable=False,
            )


def downgrade() -> None:
    for table in ("expression_checks", "hypothesis_runs"):
        with op.batch_alter_table(table) as batch:
            batch.alter_column(
                "prompt_version", existing_type=sa.String(64), type_=sa.String(32),
                existing_nullable=False,
            )
