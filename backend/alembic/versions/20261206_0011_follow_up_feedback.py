"""add follow up feedback

Revision ID: 20261206_0011
Revises: 20261206_0010

只新增一张表，不改动既有数据。
"""

from alembic import op
import sqlalchemy as sa

revision = "20261206_0011"
down_revision = "20261206_0010"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "follow_up_feedback",
        sa.Column("id", sa.String(length=32), nullable=False),
        sa.Column("user_id", sa.String(length=32), nullable=False),
        sa.Column("event_id", sa.String(length=32), nullable=False),
        sa.Column("communicated", sa.String(length=16), nullable=False),
        sa.Column("got_new_info", sa.String(length=16), nullable=False),
        sa.Column("helpfulness", sa.String(length=16), nullable=False),
        sa.Column("feeling_note", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.CheckConstraint(
            "communicated IN ('yes', 'no', 'planned')",
            name="ck_follow_up_communicated",
        ),
        sa.CheckConstraint(
            "got_new_info IN ('yes', 'no', 'unclear')",
            name="ck_follow_up_new_info",
        ),
        sa.CheckConstraint(
            "helpfulness IN ('helpful', 'neutral', 'not_helpful')",
            name="ck_follow_up_helpfulness",
        ),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["event_id"], ["events.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", "event_id", name="uq_follow_up_user_event"),
    )
    op.create_index("ix_follow_up_feedback_user_id", "follow_up_feedback", ["user_id"])
    op.create_index(
        "ix_follow_up_feedback_event_id", "follow_up_feedback", ["event_id"]
    )


def downgrade() -> None:
    op.drop_index("ix_follow_up_feedback_event_id", table_name="follow_up_feedback")
    op.drop_index("ix_follow_up_feedback_user_id", table_name="follow_up_feedback")
    op.drop_table("follow_up_feedback")