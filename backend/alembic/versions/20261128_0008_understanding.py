"""understanding card and hypothesis reflections

Revision ID: 20261128_0008
Revises: 20261126_0007
Create Date: 2026-11-28

"""
from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "20261128_0008"
down_revision: Union[str, None] = "20261126_0007"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "understanding_reflections",
        sa.Column("id", sa.String(length=32), nullable=False),
        sa.Column("event_id", sa.String(length=32), nullable=False),
        sa.Column("user_id", sa.String(length=32), nullable=False),
        sa.Column("hypothesis_id", sa.String(length=32), nullable=True),
        sa.Column("partner_field", sa.String(length=16), nullable=True),
        sa.Column("partner_hash", sa.String(length=64), nullable=True),
        sa.Column("decision", sa.String(length=24), nullable=False),
        sa.Column("note", sa.Text(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(),
            nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(),
            nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP"),
        ),
        sa.CheckConstraint(
            "decision IN ('adjust', 'unsure', 'different', 'skip')",
            name="ck_understanding_decision",
        ),
        sa.ForeignKeyConstraint(
            ["event_id"], ["events.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["hypothesis_id"], ["hypotheses.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "user_id", "event_id", name="uq_understanding_user_event"
        ),
    )
    op.create_index(
        "ix_understanding_reflections_event_id",
        "understanding_reflections",
        ["event_id"],
    )
    op.create_index(
        "ix_understanding_reflections_user_id",
        "understanding_reflections",
        ["user_id"],
    )
    op.create_index(
        "ix_understanding_reflections_hypothesis_id",
        "understanding_reflections",
        ["hypothesis_id"],
    )

    op.create_table(
        "hypothesis_reflections",
        sa.Column("id", sa.String(length=32), nullable=False),
        sa.Column("event_id", sa.String(length=32), nullable=False),
        sa.Column("user_id", sa.String(length=32), nullable=False),
        sa.Column("hypothesis_id", sa.String(length=32), nullable=False),
        sa.Column("decision", sa.String(length=24), nullable=False),
        sa.Column("note", sa.Text(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(),
            nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(),
            nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP"),
        ),
        sa.CheckConstraint(
            "decision IN ('more_understandable', 'still_possible', "
            "'less_fit', 'insufficient', 'no_judgment')",
            name="ck_hypothesis_reflection_decision",
        ),
        sa.ForeignKeyConstraint(
            ["event_id"], ["events.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["hypothesis_id"], ["hypotheses.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "user_id",
            "hypothesis_id",
            name="uq_hypothesis_reflection_user_hypothesis",
        ),
    )
    op.create_index(
        "ix_hypothesis_reflections_event_id",
        "hypothesis_reflections",
        ["event_id"],
    )
    op.create_index(
        "ix_hypothesis_reflections_user_id",
        "hypothesis_reflections",
        ["user_id"],
    )
    op.create_index(
        "ix_hypothesis_reflections_hypothesis_id",
        "hypothesis_reflections",
        ["hypothesis_id"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_hypothesis_reflections_hypothesis_id",
        table_name="hypothesis_reflections",
    )
    op.drop_index(
        "ix_hypothesis_reflections_user_id",
        table_name="hypothesis_reflections",
    )
    op.drop_index(
        "ix_hypothesis_reflections_event_id",
        table_name="hypothesis_reflections",
    )
    op.drop_table("hypothesis_reflections")

    op.drop_index(
        "ix_understanding_reflections_hypothesis_id",
        table_name="understanding_reflections",
    )
    op.drop_index(
        "ix_understanding_reflections_user_id",
        table_name="understanding_reflections",
    )
    op.drop_index(
        "ix_understanding_reflections_event_id",
        table_name="understanding_reflections",
    )
    op.drop_table("understanding_reflections")
