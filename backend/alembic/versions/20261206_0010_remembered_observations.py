"""add remembered observations for cross-event prompts

Revision ID: 20261206_0010
Revises: 20261205_0009

只新增一张表，不改动任何既有表或既有数据。
"""

from alembic import op
import sqlalchemy as sa

revision = "20261206_0010"
down_revision = "20261205_0009"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "remembered_observations",
        sa.Column("id", sa.String(length=32), nullable=False),
        sa.Column("user_id", sa.String(length=32), nullable=False),
        sa.Column("event_id", sa.String(length=32), nullable=False),
        sa.Column("observation_id", sa.String(length=32), nullable=False),
        sa.Column("decision", sa.String(length=16), nullable=False),
        sa.Column("note", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.CheckConstraint(
            "decision IN ('similar', 'different', 'unsure', 'muted')",
            name="ck_remembered_observations_decision",
        ),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["event_id"], ["events.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["observation_id"], ["long_term_observations.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "observation_id", "event_id", name="uq_remembered_observation_event"
        ),
    )
    op.create_index(
        "ix_remembered_observations_user_id",
        "remembered_observations",
        ["user_id"],
    )
    op.create_index(
        "ix_remembered_observations_event_id",
        "remembered_observations",
        ["event_id"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_remembered_observations_event_id", table_name="remembered_observations"
    )
    op.drop_index(
        "ix_remembered_observations_user_id", table_name="remembered_observations"
    )
    op.drop_table("remembered_observations")