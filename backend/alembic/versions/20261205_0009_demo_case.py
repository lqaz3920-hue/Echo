"""identify fictional demo cases

Revision ID: 20261205_0009
Revises: 20261128_0008
"""

from alembic import op
import sqlalchemy as sa

revision = "20261205_0009"
down_revision = "20261128_0008"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("events", sa.Column("demo_case", sa.String(16), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("events") as batch:
        batch.drop_column("demo_case")
