"""zhihu search runs

Revision ID: 20261123_0004
Revises: 20261123_0003
Create Date: 2026-11-24

"""
from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "20261123_0004"
down_revision: Union[str, None] = "20261123_0003"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "zhihu_search_runs",
        sa.Column("id", sa.String(length=32), nullable=False),
        sa.Column("event_id", sa.String(length=32), nullable=False),
        sa.Column("user_id", sa.String(length=32), nullable=False),
        sa.Column("query_scrubbed", sa.String(length=100), nullable=False),
        sa.Column("results_json", sa.Text(), nullable=False),
        sa.Column("mode", sa.String(length=16), nullable=False),
        sa.Column("provider", sa.String(length=80), nullable=False),
        sa.Column(
            "result_count",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("0"),
        ),
        sa.Column(
            "from_cache",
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
            "length(query_scrubbed) BETWEEN 1 AND 100",
            name="ck_zhihu_search_runs_query_length",
        ),
        sa.CheckConstraint(
            "result_count >= 0", name="ck_zhihu_search_runs_result_count"
        ),
        sa.ForeignKeyConstraint(["event_id"], ["events.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_zhihu_search_runs_event_id", "zhihu_search_runs", ["event_id"]
    )
    op.create_index(
        "ix_zhihu_search_runs_user_id", "zhihu_search_runs", ["user_id"]
    )
    op.create_index(
        "ix_zhihu_search_runs_event_created",
        "zhihu_search_runs",
        ["event_id", "created_at"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_zhihu_search_runs_event_created", table_name="zhihu_search_runs"
    )
    op.drop_index("ix_zhihu_search_runs_user_id", table_name="zhihu_search_runs")
    op.drop_index("ix_zhihu_search_runs_event_id", table_name="zhihu_search_runs")
    op.drop_table("zhihu_search_runs")
