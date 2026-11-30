"""Private demo rooms: each room is its own database; the shared demo is untouched."""
import pytest

from core import db
from seed import generate_data


@pytest.fixture
def rooms_root(tmp_path, monkeypatch):
    monkeypatch.delenv("BALLROOM_DB", raising=False)
    monkeypatch.setattr(db, "ROOT", tmp_path)
    state = {"room": None}
    db.set_room_provider(lambda: state["room"])
    yield state
    db.set_room_provider(None)


def test_room_codes_are_validated():
    assert db.valid_room("AB12cd") == "ab12cd"
    for bad in (None, "", "a", "../etc", "room with space", "x" * 40):
        assert db.valid_room(bad) is None
    assert db.valid_room(db.new_room_code())


def test_rooms_are_isolated(rooms_root):
    rooms_root["room"] = None
    generate_data.build()
    shared = db.db_path()
    rooms_root["room"] = "alpha1"
    generate_data.build()
    assert db.db_path().name == "alpha1.db" and db.db_path().parent.name == "rooms"
    assert db.db_path() != shared
    # Something done in room alpha1 does not show up in the shared demo.
    cid = db.get_live_comp_id()
    db.start_next_heat(cid)
    assert db.get_stage() == "B"
    rooms_root["room"] = None
    assert db.get_stage() == "A"
    rooms_root["room"] = "alpha1"
    assert db.get_stage() == "B"
    assert db.seeded_on() is not None
