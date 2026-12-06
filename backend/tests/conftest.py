from __future__ import annotations

import os
from collections.abc import Generator

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings
from app.db.base import Base
from app.db.session import create_db_engine, get_db
from app.main import create_app

# 让测试导入阶段不依赖真实开发数据库。
os.environ.setdefault("APP_ENV", "test")


@pytest.fixture()
def app_instance(tmp_path, monkeypatch) -> Generator[FastAPI, None, None]:
    monkeypatch.setenv("APP_ENV", "test")
    monkeypatch.setenv("DEBUG", "true")
    monkeypatch.setenv("STAGE", "8")
    monkeypatch.setenv("APP_VERSION", "0.8.0")
    monkeypatch.setenv("SESSION_SECRET", "test-session-secret-0123456789abcdef")
    monkeypatch.setenv("COOKIE_SECURE", "false")
    monkeypatch.setenv("COOKIE_SAMESITE", "lax")
    monkeypatch.setenv("LLM_MODE", "mock")
    monkeypatch.setenv("LLM_API_KEY", "")
    monkeypatch.setenv("LLM_MAX_OUTPUT_TOKENS", "3000")
    monkeypatch.setenv("ZHIHU_MODE", "mock")
    monkeypatch.setenv("ZHIHU_ACCESS_SECRET", "")
    monkeypatch.setenv(
        "DATABASE_URL", f"sqlite:///{(tmp_path / 'test.db').as_posix()}"
    )
    get_settings.cache_clear()

    engine = create_db_engine(f"sqlite:///{(tmp_path / 'test.db').as_posix()}")
    Base.metadata.create_all(engine)
    testing_session = sessionmaker(
        bind=engine,
        autoflush=False,
        autocommit=False,
        expire_on_commit=False,
    )

    app = create_app()
    app.state.testing_session = testing_session

    def override_get_db() -> Generator[Session, None, None]:
        db = testing_session()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    try:
        yield app
    finally:
        app.dependency_overrides.clear()
        engine.dispose()
        get_settings.cache_clear()


@pytest.fixture()
def client(app_instance: FastAPI) -> Generator[TestClient, None, None]:
    with TestClient(app_instance, base_url="http://testserver") as test_client:
        yield test_client


@pytest.fixture()
def second_client(app_instance: FastAPI) -> Generator[TestClient, None, None]:
    with TestClient(app_instance, base_url="http://testserver") as test_client:
        yield test_client
