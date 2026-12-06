"""invites, participants and shared narratives

Revision ID: 20261126_0005
Revises: 20261123_0004
Create Date: 2026-11-26

"""
from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "20261126_0005"
down_revision: Union[str, None] = "20261123_0004"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "invites",
        sa.Column("id", sa.String(length=32), nullable=False),
        sa.Column("event_id", sa.String(length=32), nullable=False),
        sa.Column("token_hash", sa.String(length=64), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("estimated_minutes", sa.Integer(), nullable=False),
        sa.Column("expires_at", sa.DateTime(), nullable=False),
        sa.Column("accepted_user_id", sa.String(length=32), nullable=True),
        sa.Column("accepted_at", sa.DateTime(), nullable=True),
        sa.Column("declined_at", sa.DateTime(), nullable=True),
        sa.Column("deferred_at", sa.DateTime(), nullable=True),
        sa.Column("revoked_at", sa.DateTime(), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(), nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP"),
        ),
        sa.Column(
            "updated_at", sa.DateTime(), nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP"),
        ),
        sa.CheckConstraint(
            "status IN ('active', 'deferred', 'accepted', 'declined', "
            "'revoked', 'left')",
            name="ck_invites_status",
        ),
        sa.CheckConstraint(
            "estimated_minutes BETWEEN 5 AND 120",
            name="ck_invites_estimated_minutes",
        ),
        sa.ForeignKeyConstraint(["event_id"], ["events.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["accepted_user_id"], ["users.id"], ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("event_id", name="uq_invites_event"),
        sa.UniqueConstraint("token_hash"),
    )
    op.create_index("ix_invites_event_id", "invites", ["event_id"])
    op.create_index("ix_invites_token_hash", "invites", ["token_hash"])
    op.create_index(
        "ix_invites_accepted_user_id", "invites", ["accepted_user_id"]
    )
    op.create_index("ix_invites_event_status", "invites", ["event_id", "status"])

    op.create_table(
        "event_participants",
        sa.Column("id", sa.String(length=32), nullable=False),
        sa.Column("event_id", sa.String(length=32), nullable=False),
        sa.Column("user_id", sa.String(length=32), nullable=False),
        sa.Column("invite_id", sa.String(length=32), nullable=True),
        sa.Column(
            "joined_at", sa.DateTime(), nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP"),
        ),
        sa.Column("left_at", sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(["event_id"], ["events.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["invite_id"], ["invites.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "event_id", "user_id", name="uq_participants_event_user"
        ),
    )
    op.create_index(
        "ix_event_participants_event_id", "event_participants", ["event_id"]
    )
    op.create_index(
        "ix_event_participants_user_id", "event_participants", ["user_id"]
    )
    op.create_index(
        "ix_event_participants_invite_id", "event_participants", ["invite_id"]
    )
    op.create_index(
        "ix_participants_event_left", "event_participants", ["event_id", "left_at"]
    )

    op.create_table(
        "participant_narratives",
        sa.Column("id", sa.String(length=32), nullable=False),
        sa.Column("event_id", sa.String(length=32), nullable=False),
        sa.Column("user_id", sa.String(length=32), nullable=False),
        sa.Column("memory", sa.Text(), nullable=False),
        sa.Column("known_info", sa.Text(), nullable=False),
        sa.Column("feelings", sa.Text(), nullable=False),
        sa.Column("hope", sa.Text(), nullable=False),
        sa.Column("share_memory", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("share_known_info", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("share_feelings", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("share_hope", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("shared_snapshot_json", sa.Text(), nullable=True),
        sa.Column("shared_at", sa.DateTime(), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(), nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP"),
        ),
        sa.Column(
            "updated_at", sa.DateTime(), nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP"),
        ),
        sa.CheckConstraint(
            "length(memory) <= 3000 AND length(known_info) <= 3000 "
            "AND length(feelings) <= 3000 AND length(hope) <= 3000",
            name="ck_participant_narratives_lengths",
        ),
        sa.ForeignKeyConstraint(["event_id"], ["events.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "event_id", "user_id", name="uq_participant_narratives_event_user"
        ),
    )
    op.create_index(
        "ix_participant_narratives_event_id",
        "participant_narratives",
        ["event_id"],
    )
    op.create_index(
        "ix_participant_narratives_user_id",
        "participant_narratives",
        ["user_id"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_participant_narratives_user_id",
        table_name="participant_narratives",
    )
    op.drop_index(
        "ix_participant_narratives_event_id",
        table_name="participant_narratives",
    )
    op.drop_table("participant_narratives")

    op.drop_index(
        "ix_participants_event_left", table_name="event_participants"
    )
    op.drop_index(
        "ix_event_participants_invite_id", table_name="event_participants"
    )
    op.drop_index(
        "ix_event_participants_user_id", table_name="event_participants"
    )
    op.drop_index(
        "ix_event_participants_event_id", table_name="event_participants"
    )
    op.drop_table("event_participants")

    op.drop_index("ix_invites_event_status", table_name="invites")
    op.drop_index("ix_invites_accepted_user_id", table_name="invites")
    op.drop_index("ix_invites_token_hash", table_name="invites")
    op.drop_index("ix_invites_event_id", table_name="invites")
    op.drop_table("invites")
