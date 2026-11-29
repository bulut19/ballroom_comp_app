import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


@pytest.fixture
def temp_db(tmp_path, monkeypatch):
    """Point core.db at a throwaway database file."""
    path = tmp_path / "test.db"
    monkeypatch.setenv("BALLROOM_DB", str(path))
    return path
