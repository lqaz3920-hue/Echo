from __future__ import annotations

from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect, text

from app.ai.prompts import EXPRESSION_PROMPT_VERSION, HYPOTHESIS_PROMPT_VERSION

BACKEND_DIR = Path(__file__).resolve().parents[1]


def test_alembic_upgrade_from_empty_database(tmp_path) -> None:
    db_path = tmp_path / "migrated.db"
    assert not db_path.exists()

    config = Config(str(BACKEND_DIR / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    config.set_main_option("prepend_sys_path", str(BACKEND_DIR))
    config.set_main_option("sqlalchemy.url", f"sqlite:///{db_path.as_posix()}")

    command.upgrade(config, "head")

    engine = create_engine(f"sqlite:///{db_path.as_posix()}")
    try:
        inspector = inspect(engine)
        tables = set(inspector.get_table_names())
        assert {
            "alembic_version",
            "users",
            "sessions",
            "events",
            "narratives",
            "consents",
            "analysis_runs",
            "analysis_items",
            "hypothesis_runs",
            "hypotheses",
            "expression_checks",
            "zhihu_search_runs",
            "invites",
            "event_participants",
            "participant_narratives",
            "experience_cards",
            "long_term_observations",
            "saved_zhihu_references",
            "understanding_reflections",
            "hypothesis_reflections",
            "remembered_observations",
            "follow_up_feedback",
        } <= tables

        event_indexes = {index["name"] for index in inspector.get_indexes("events")}
        assert "ix_events_owner_id" in event_indexes

        session_indexes = {
            index["name"] for index in inspector.get_indexes("sessions")
        }
        assert "ix_sessions_token_hash" in session_indexes
        assert "ix_sessions_expires_at" in session_indexes

        analysis_indexes = {
            index["name"] for index in inspector.get_indexes("analysis_items")
        }
        assert "ix_analysis_items_run_order" in analysis_indexes

        with engine.connect() as connection:
            revision = connection.execute(
                text("SELECT version_num FROM alembic_version")
            ).scalar_one()
        assert revision == "20261206_0013"
        assert "external_calls" in tables
        assert "demo_case" in {column["name"] for column in inspector.get_columns("events")}

        hypothesis_columns = {
            column["name"]: column["type"]
            for column in inspector.get_columns("hypothesis_runs")
        }
        expression_columns = {
            column["name"]: column["type"]
            for column in inspector.get_columns("expression_checks")
        }
        assert "analysis_run_id" in hypothesis_columns
        assert "analysis_fingerprint" in hypothesis_columns
        assert "analysis_run_id" in expression_columns
        assert "analysis_fingerprint" in expression_columns
        assert hypothesis_columns["prompt_version"].length >= len(HYPOTHESIS_PROMPT_VERSION)
        assert expression_columns["prompt_version"].length >= len(EXPRESSION_PROMPT_VERSION)
    finally:
        engine.dispose()


def test_alembic_downgrade_removes_business_tables(tmp_path) -> None:
    db_path = tmp_path / "downgraded.db"
    config = Config(str(BACKEND_DIR / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    config.set_main_option("prepend_sys_path", str(BACKEND_DIR))
    config.set_main_option("sqlalchemy.url", f"sqlite:///{db_path.as_posix()}")

    command.upgrade(config, "head")
    command.downgrade(config, "base")

    engine = create_engine(f"sqlite:///{db_path.as_posix()}")
    try:
        tables = set(inspect(engine).get_table_names())
        assert "users" not in tables
        assert "sessions" not in tables
        assert "events" not in tables
        assert "narratives" not in tables
        assert "consents" not in tables
        assert "analysis_runs" not in tables
        assert "analysis_items" not in tables
        assert "hypothesis_runs" not in tables
        assert "hypotheses" not in tables
        assert "expression_checks" not in tables
        assert "zhihu_search_runs" not in tables
        assert "invites" not in tables
        assert "event_participants" not in tables
        assert "participant_narratives" not in tables
        assert "experience_cards" not in tables
        assert "long_term_observations" not in tables
        assert "saved_zhihu_references" not in tables
        assert "understanding_reflections" not in tables
        assert "hypothesis_reflections" not in tables
        assert "remembered_observations" not in tables
        assert "follow_up_feedback" not in tables
    finally:
        engine.dispose()
