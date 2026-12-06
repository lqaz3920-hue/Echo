"""possible worlds and expression checks

Revision ID: 20261123_0003
Revises: 20261123_0002
Create Date: 2026-11-24

"""
from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "20261123_0003"
down_revision: Union[str, None] = "20261123_0002"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "hypothesis_runs",
        sa.Column("id", sa.String(length=32), nullable=False),
        sa.Column("event_id", sa.String(length=32), nullable=False),
        sa.Column("user_id", sa.String(length=32), nullable=False),
        sa.Column("narrative_id", sa.String(length=32), nullable=False),
        sa.Column("narrative_hash", sa.String(length=64), nullable=False),
        sa.Column("provider", sa.String(length=80), nullable=False),
        sa.Column("model", sa.String(length=120), nullable=False),
        sa.Column("mode", sa.String(length=16), nullable=False),
        sa.Column(
            "is_ai_generated",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
        sa.Column("prompt_version", sa.String(length=32), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(),
            nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP"),
        ),
        sa.CheckConstraint(
            "mode IN ('mock', 'real')", name="ck_hypothesis_runs_mode"
        ),
        sa.ForeignKeyConstraint(["event_id"], ["events.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["narrative_id"], ["narratives.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_hypothesis_runs_event_id", "hypothesis_runs", ["event_id"]
    )
    op.create_index("ix_hypothesis_runs_user_id", "hypothesis_runs", ["user_id"])
    op.create_index(
        "ix_hypothesis_runs_narrative_id", "hypothesis_runs", ["narrative_id"]
    )

    op.create_table(
        "hypotheses",
        sa.Column("id", sa.String(length=32), nullable=False),
        sa.Column("run_id", sa.String(length=32), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("why_compatible", sa.Text(), nullable=False),
        sa.Column("missing_info", sa.Text(), nullable=False),
        sa.Column("gentle_question", sa.Text(), nullable=False),
        sa.Column(
            "order_index",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("0"),
        ),
        sa.Column(
            "created_at",
            sa.DateTime(),
            nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP"),
        ),
        sa.CheckConstraint(
            "length(name) BETWEEN 1 AND 120", name="ck_hypotheses_name_length"
        ),
        sa.CheckConstraint(
            "length(description) BETWEEN 1 AND 2000",
            name="ck_hypotheses_description_length",
        ),
        sa.ForeignKeyConstraint(
            ["run_id"], ["hypothesis_runs.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_hypotheses_run_id", "hypotheses", ["run_id"])
    op.create_index(
        "ix_hypotheses_run_order", "hypotheses", ["run_id", "order_index"]
    )

    op.create_table(
        "expression_checks",
        sa.Column("id", sa.String(length=32), nullable=False),
        sa.Column("event_id", sa.String(length=32), nullable=False),
        sa.Column("user_id", sa.String(length=32), nullable=False),
        sa.Column("narrative_id", sa.String(length=32), nullable=False),
        sa.Column("narrative_hash", sa.String(length=64), nullable=False),
        sa.Column("hypotheses_run_id", sa.String(length=32), nullable=True),
        sa.Column("draft_text", sa.Text(), nullable=False),
        sa.Column("feedback_json", sa.Text(), nullable=False),
        sa.Column("provider", sa.String(length=80), nullable=False),
        sa.Column("model", sa.String(length=120), nullable=False),
        sa.Column("mode", sa.String(length=16), nullable=False),
        sa.Column(
            "is_ai_generated",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
        sa.Column("prompt_version", sa.String(length=32), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(),
            nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP"),
        ),
        sa.CheckConstraint(
            "mode IN ('mock', 'real')", name="ck_expression_checks_mode"
        ),
        sa.CheckConstraint(
            "length(draft_text) BETWEEN 1 AND 3000",
            name="ck_expression_checks_draft_length",
        ),
        sa.ForeignKeyConstraint(["event_id"], ["events.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["narrative_id"], ["narratives.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["hypotheses_run_id"],
            ["hypothesis_runs.id"],
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_expression_checks_event_id", "expression_checks", ["event_id"]
    )
    op.create_index(
        "ix_expression_checks_user_id", "expression_checks", ["user_id"]
    )
    op.create_index(
        "ix_expression_checks_narrative_id",
        "expression_checks",
        ["narrative_id"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_expression_checks_narrative_id", table_name="expression_checks"
    )
    op.drop_index("ix_expression_checks_user_id", table_name="expression_checks")
    op.drop_index("ix_expression_checks_event_id", table_name="expression_checks")
    op.drop_table("expression_checks")

    op.drop_index("ix_hypotheses_run_order", table_name="hypotheses")
    op.drop_index("ix_hypotheses_run_id", table_name="hypotheses")
    op.drop_table("hypotheses")

    op.drop_index(
        "ix_hypothesis_runs_narrative_id", table_name="hypothesis_runs"
    )
    op.drop_index("ix_hypothesis_runs_user_id", table_name="hypothesis_runs")
    op.drop_index("ix_hypothesis_runs_event_id", table_name="hypothesis_runs")
    op.drop_table("hypothesis_runs")
