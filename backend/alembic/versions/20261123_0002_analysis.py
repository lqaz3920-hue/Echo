"""narratives, consent and AI analysis results

Revision ID: 20261123_0002
Revises: 20261123_0001
Create Date: 2026-11-23

"""
from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "20261123_0002"
down_revision: Union[str, None] = "20261123_0001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "narratives",
        sa.Column("id", sa.String(length=32), nullable=False),
        sa.Column("event_id", sa.String(length=32), nullable=False),
        sa.Column("user_id", sa.String(length=32), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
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
            "length(content) BETWEEN 1 AND 5000",
            name="ck_narratives_content_length",
        ),
        sa.ForeignKeyConstraint(["event_id"], ["events.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("event_id", "user_id", name="uq_narratives_event_user"),
    )
    op.create_index("ix_narratives_event_id", "narratives", ["event_id"])
    op.create_index("ix_narratives_user_id", "narratives", ["user_id"])

    op.create_table(
        "consents",
        sa.Column("id", sa.String(length=32), nullable=False),
        sa.Column("user_id", sa.String(length=32), nullable=False),
        sa.Column("event_id", sa.String(length=32), nullable=True),
        sa.Column("kind", sa.String(length=40), nullable=False),
        sa.Column("policy_version", sa.String(length=32), nullable=False),
        sa.Column(
            "granted_at",
            sa.DateTime(),
            nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP"),
        ),
        sa.Column("revoked_at", sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(["event_id"], ["events.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_consents_user_id", "consents", ["user_id"])
    op.create_index("ix_consents_event_id", "consents", ["event_id"])
    op.create_index("ix_consents_kind", "consents", ["kind"])
    op.create_index(
        "ix_consents_lookup",
        "consents",
        ["user_id", "event_id", "kind", "revoked_at"],
    )

    op.create_table(
        "analysis_runs",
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
            "mode IN ('mock', 'real')", name="ck_analysis_runs_mode"
        ),
        sa.ForeignKeyConstraint(["event_id"], ["events.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["narrative_id"], ["narratives.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_analysis_runs_event_id", "analysis_runs", ["event_id"])
    op.create_index("ix_analysis_runs_user_id", "analysis_runs", ["user_id"])
    op.create_index(
        "ix_analysis_runs_narrative_id", "analysis_runs", ["narrative_id"]
    )

    op.create_table(
        "analysis_items",
        sa.Column("id", sa.String(length=32), nullable=False),
        sa.Column("run_id", sa.String(length=32), nullable=False),
        sa.Column("category", sa.String(length=16), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("source_excerpt", sa.Text(), nullable=True),
        sa.Column(
            "order_index",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("0"),
        ),
        sa.Column(
            "user_edited",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
        sa.Column(
            "created_at",
            sa.DateTime(),
            nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP"),
        ),
        sa.CheckConstraint(
            "category IN ('fact', 'inference', 'expectation', 'unknown')",
            name="ck_analysis_items_category",
        ),
        sa.CheckConstraint(
            "length(text) BETWEEN 1 AND 1000",
            name="ck_analysis_items_text_length",
        ),
        sa.ForeignKeyConstraint(
            ["run_id"], ["analysis_runs.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_analysis_items_run_id", "analysis_items", ["run_id"])
    op.create_index(
        "ix_analysis_items_run_order", "analysis_items", ["run_id", "order_index"]
    )


def downgrade() -> None:
    op.drop_index("ix_analysis_items_run_order", table_name="analysis_items")
    op.drop_index("ix_analysis_items_run_id", table_name="analysis_items")
    op.drop_table("analysis_items")

    op.drop_index("ix_analysis_runs_narrative_id", table_name="analysis_runs")
    op.drop_index("ix_analysis_runs_user_id", table_name="analysis_runs")
    op.drop_index("ix_analysis_runs_event_id", table_name="analysis_runs")
    op.drop_table("analysis_runs")

    op.drop_index("ix_consents_lookup", table_name="consents")
    op.drop_index("ix_consents_kind", table_name="consents")
    op.drop_index("ix_consents_event_id", table_name="consents")
    op.drop_index("ix_consents_user_id", table_name="consents")
    op.drop_table("consents")

    op.drop_index("ix_narratives_user_id", table_name="narratives")
    op.drop_index("ix_narratives_event_id", table_name="narratives")
    op.drop_table("narratives")
