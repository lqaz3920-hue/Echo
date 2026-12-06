"""analysis context for hypotheses and expression checks

Revision ID: 20261126_0006
Revises: 20261126_0005
Create Date: 2026-11-26

"""
from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "20261126_0006"
down_revision: Union[str, None] = "20261126_0005"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("hypothesis_runs") as batch:
        batch.add_column(
            sa.Column("analysis_run_id", sa.String(length=32), nullable=True)
        )
        batch.add_column(
            sa.Column("analysis_fingerprint", sa.String(length=64), nullable=True)
        )
        batch.create_foreign_key(
            "fk_hypothesis_runs_analysis_run_id",
            "analysis_runs",
            ["analysis_run_id"],
            ["id"],
            ondelete="SET NULL",
        )
        batch.create_index(
            "ix_hypothesis_runs_analysis_run_id", ["analysis_run_id"]
        )

    with op.batch_alter_table("expression_checks") as batch:
        batch.add_column(
            sa.Column("analysis_run_id", sa.String(length=32), nullable=True)
        )
        batch.add_column(
            sa.Column("analysis_fingerprint", sa.String(length=64), nullable=True)
        )
        batch.create_foreign_key(
            "fk_expression_checks_analysis_run_id",
            "analysis_runs",
            ["analysis_run_id"],
            ["id"],
            ondelete="SET NULL",
        )
        batch.create_index(
            "ix_expression_checks_analysis_run_id", ["analysis_run_id"]
        )


def downgrade() -> None:
    with op.batch_alter_table("expression_checks") as batch:
        batch.drop_index("ix_expression_checks_analysis_run_id")
        batch.drop_constraint(
            "fk_expression_checks_analysis_run_id", type_="foreignkey"
        )
        batch.drop_column("analysis_fingerprint")
        batch.drop_column("analysis_run_id")

    with op.batch_alter_table("hypothesis_runs") as batch:
        batch.drop_index("ix_hypothesis_runs_analysis_run_id")
        batch.drop_constraint(
            "fk_hypothesis_runs_analysis_run_id", type_="foreignkey"
        )
        batch.drop_column("analysis_fingerprint")
        batch.drop_column("analysis_run_id")
