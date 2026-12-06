"""experience cards, long-term observations and saved Zhihu references

Revision ID: 20261126_0007
Revises: 20261126_0006
Create Date: 2026-11-26

"""
from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "20261126_0007"
down_revision: Union[str, None] = "20261126_0006"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "experience_cards",
        sa.Column("id", sa.String(length=32), nullable=False),
        sa.Column("event_id", sa.String(length=32), nullable=False),
        sa.Column("user_id", sa.String(length=32), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("title", sa.String(length=120), nullable=False),
        sa.Column("noticed", sa.Text(), nullable=False),
        sa.Column("inference", sa.Text(), nullable=False),
        sa.Column("feeling_expectation", sa.Text(), nullable=False),
        sa.Column("new_info", sa.Text(), nullable=False),
        sa.Column("open_questions", sa.Text(), nullable=False),
        sa.Column("helpful_action", sa.Text(), nullable=False),
        sa.Column("takeaway", sa.Text(), nullable=False),
        sa.Column("next_action", sa.Text(), nullable=False),
        sa.Column("field_sources_json", sa.Text(), nullable=False),
        sa.Column("shared_refs_json", sa.Text(), nullable=False),
        sa.Column("shared_reflection_decision", sa.String(length=16), nullable=True),
        sa.Column("shared_reflection_note", sa.Text(), nullable=False),
        sa.Column(
            "allow_long_term",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
        sa.Column("generation_mode", sa.String(length=16), nullable=False),
        sa.Column(
            "is_ai_generated",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
        sa.Column("label", sa.String(length=80), nullable=False),
        sa.Column("confirmed_at", sa.DateTime(), nullable=True),
        sa.Column("saved_at", sa.DateTime(), nullable=True),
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
            "status IN ('draft', 'saved')",
            name="ck_experience_cards_status",
        ),
        sa.CheckConstraint(
            "generation_mode IN ('rules', 'manual', 'llm')",
            name="ck_experience_cards_generation_mode",
        ),
        sa.CheckConstraint(
            "length(title) BETWEEN 1 AND 120",
            name="ck_experience_cards_title_length",
        ),
        sa.CheckConstraint(
            "length(noticed) <= 4000 AND length(inference) <= 4000 "
            "AND length(feeling_expectation) <= 4000 "
            "AND length(new_info) <= 4000 "
            "AND length(open_questions) <= 4000 "
            "AND length(helpful_action) <= 4000 "
            "AND length(takeaway) <= 4000 "
            "AND length(next_action) <= 4000 "
            "AND length(shared_reflection_note) <= 4000",
            name="ck_experience_cards_text_lengths",
        ),
        sa.ForeignKeyConstraint(["event_id"], ["events.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_experience_cards_event_id", "experience_cards", ["event_id"]
    )
    op.create_index(
        "ix_experience_cards_user_id", "experience_cards", ["user_id"]
    )
    op.create_index(
        "ix_experience_cards_event_user",
        "experience_cards",
        ["event_id", "user_id"],
    )
    op.create_index(
        "ix_experience_cards_user_status",
        "experience_cards",
        ["user_id", "status"],
    )

    op.create_table(
        "long_term_observations",
        sa.Column("id", sa.String(length=32), nullable=False),
        sa.Column("user_id", sa.String(length=32), nullable=False),
        sa.Column("theme_key", sa.String(length=40), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("source_card_ids_json", sa.Text(), nullable=False),
        sa.Column(
            "sample_count",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("0"),
        ),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column(
            "generated_by",
            sa.String(length=16),
            nullable=False,
            server_default=sa.text("'rules'"),
        ),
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
            "status IN ('pending', 'accepted', 'watching', 'dismissed')",
            name="ck_observations_status",
        ),
        sa.CheckConstraint(
            "sample_count >= 0", name="ck_observations_sample_count"
        ),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "user_id", "theme_key", name="uq_observations_user_theme"
        ),
    )
    op.create_index(
        "ix_long_term_observations_user_id",
        "long_term_observations",
        ["user_id"],
    )
    op.create_index(
        "ix_observations_user_status",
        "long_term_observations",
        ["user_id", "status"],
    )

    op.create_table(
        "saved_zhihu_references",
        sa.Column("id", sa.String(length=32), nullable=False),
        sa.Column("event_id", sa.String(length=32), nullable=False),
        sa.Column("user_id", sa.String(length=32), nullable=False),
        sa.Column("source_run_id", sa.String(length=32), nullable=True),
        sa.Column("title", sa.String(length=300), nullable=False),
        sa.Column("author", sa.String(length=120), nullable=False),
        sa.Column("url", sa.String(length=1000), nullable=False),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("content_type", sa.String(length=40), nullable=False),
        sa.Column("provider", sa.String(length=80), nullable=False),
        sa.Column("mode", sa.String(length=16), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(),
            nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP"),
        ),
        sa.ForeignKeyConstraint(["event_id"], ["events.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["source_run_id"], ["zhihu_search_runs.id"], ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "event_id",
            "user_id",
            "url",
            name="uq_zhihu_refs_event_user_url",
        ),
    )
    op.create_index(
        "ix_saved_zhihu_references_event_id",
        "saved_zhihu_references",
        ["event_id"],
    )
    op.create_index(
        "ix_saved_zhihu_references_user_id",
        "saved_zhihu_references",
        ["user_id"],
    )
    op.create_index(
        "ix_zhihu_refs_event_user",
        "saved_zhihu_references",
        ["event_id", "user_id"],
    )


def downgrade() -> None:
    op.drop_index("ix_zhihu_refs_event_user", table_name="saved_zhihu_references")
    op.drop_index(
        "ix_saved_zhihu_references_user_id",
        table_name="saved_zhihu_references",
    )
    op.drop_index(
        "ix_saved_zhihu_references_event_id",
        table_name="saved_zhihu_references",
    )
    op.drop_table("saved_zhihu_references")

    op.drop_index(
        "ix_observations_user_status", table_name="long_term_observations"
    )
    op.drop_index(
        "ix_long_term_observations_user_id",
        table_name="long_term_observations",
    )
    op.drop_table("long_term_observations")

    op.drop_index(
        "ix_experience_cards_user_status", table_name="experience_cards"
    )
    op.drop_index(
        "ix_experience_cards_event_user", table_name="experience_cards"
    )
    op.drop_index(
        "ix_experience_cards_user_id", table_name="experience_cards"
    )
    op.drop_index(
        "ix_experience_cards_event_id", table_name="experience_cards"
    )
    op.drop_table("experience_cards")
