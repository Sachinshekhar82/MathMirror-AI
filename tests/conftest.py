"""Pytest configuration ensuring backend package is importable."""

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
BACKEND_DIR = ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.session_store import session_store  # noqa: E402


@pytest.fixture(autouse=True)
def reset_session_store():
    session_store.clear()
    yield
    session_store.clear()
