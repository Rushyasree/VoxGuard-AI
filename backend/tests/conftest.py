"""Pytest fixtures providing isolated SQLite storage and FastAPI TestClient."""

from __future__ import annotations

from pathlib import Path
from typing import Iterator

import pytest
from fastapi.testclient import TestClient

from app.config import DEFAULT_POLICIES_PATH, Settings
from app.main import create_app


@pytest.fixture()
def client(tmp_path: Path) -> Iterator[TestClient]:
    """Create a FastAPI TestClient backed by an isolated temporary SQLite database."""
    db_file = tmp_path / "test_voxguard.db"
    test_settings = Settings(
        database_path=str(db_file),
        policies_path=str(DEFAULT_POLICIES_PATH),
    )
    app = create_app(settings=test_settings)
    with TestClient(app) as test_client:
        yield test_client
