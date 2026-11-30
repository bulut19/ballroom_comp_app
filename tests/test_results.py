"""Phase 5: published results through the adapter, Round & Final Results shaping."""
import pytest

from core import db
from core.adapters import mock
from seed import generate_data


@pytest.fixture
def stage_c(temp_db):
    ids = generate_data.build()
    cid = ids["lone_star"]
    db.start_next_heat(cid)
    db.add_delay(cid)
    db.post_callbacks(cid)
    db.post_finals(cid)
    return ids


def _event(ids, name):
    conn = db.connect()
    try:
        return conn.execute("SELECT event_id FROM events WHERE comp_id=? AND name=?", (ids["lone_star"], name)).fetchone()[0]
    finally:
        conn.close()


def test_cha_cha_final_3rd_of_6_with_j1_to_j7(stage_c):
    d = db.get_round_results(stage_c["maya"], _event(stage_c, "Collegiate Silver Latin Cha Cha"))
    assert d["headline"] == "Final: 3rd of 6" and d["couple_number"] == 214 and d["field_size"] == 15
    qf, sf, final = d["rounds"]
    assert [j["label"] for j in final["judges"]] == [f"J{i}" for i in range(1, 8)]
    assert all(j["full_name"] for j in final["judges"])
    assert final["mine"]["marks"] == [3, 2, 4, 3, 2, 3, 3] and final["mine"]["place"] == 3
    assert (qf["mine"]["total"], qf["mine"]["marks"]) == (5, [True, True, False, True, True, False, True])
    assert sf["mine"]["total"] == 6 and sf["mine"]["advanced"]
    assert len(qf["rows"]) == 15 and len(sf["rows"]) == 12 and len(final["rows"]) == 6
    assert sorted(r["place"] for r in final["rows"]) == [1, 2, 3, 4, 5, 6]


def test_results_list_matches_design_cards(stage_c):
    cards = {r["label"]: r for r in db.list_results(stage_c["maya"], stage_c["lone_star"])}
    assert cards["Silver Latin · Cha Cha"]["text"] == "Final · 3rd of 6 · 7 judges scored"
    assert cards["Silver Latin · Rumba"]["text"] == "Semifinal · 6 of 7 judges recalled you"
    assert cards["Silver Latin · Rumba"]["pill"][0] == "ADVANCED"  # final not danced yet -> not posted
    assert cards["Silver Smooth · Waltz"]["pill"][0] == "TBA"         # pending TBA never has results


def test_results_only_for_danced_heats(stage_c):
    rumba = db.get_round_results(stage_c["maya"], _event(stage_c, "Collegiate Silver Latin Rumba"))
    assert [r["posted"] for r in rumba["rounds"]] == [True, True, False]


def test_callback_matrix_greys_non_advancers(stage_c):
    d = db.get_round_results(stage_c["maya"], _event(stage_c, "Collegiate Silver Latin Cha Cha"))
    qf = d["rounds"][0]
    assert sum(r["advanced"] for r in qf["rows"]) == 12
    assert all(r["total"] == sum(r["marks"]) for r in qf["rows"])


def test_adapter_is_idempotent(stage_c):
    conn = db.connect()
    before = conn.execute("SELECT COUNT(*) FROM callback_marks").fetchone()[0]
    with db.tx() as c:
        assert mock.MockAdapter().import_results(c, stage_c["lone_star"])["rounds"] == 0
    after = conn.execute("SELECT COUNT(*) FROM callback_marks").fetchone()[0]
    conn.close()
    assert before == after


def test_round_posted_notifications(stage_c):
    bodies = [n["payload"]["body"] for n in db.get_notifications(stage_c["maya"], "results")]
    assert any("Cha Cha final: you placed 3rd of 6 (15 couples entered)" in b for b in bodies)


def test_skating_system_majority():
    # 7 judges; couple 3 has 6 marks at 3rd or better but only 2 at 2nd or better.
    marks = {1: [1, 1, 1, 2, 1, 1, 2], 2: [2, 3, 2, 1, 3, 2, 1], 3: [3, 2, 4, 3, 2, 3, 3],
             4: [4, 4, 3, 4, 4, 4, 4], 5: [5, 5, 5, 5, 5, 6, 5], 6: [6, 6, 6, 6, 6, 5, 6]}
    places = mock.skating_places(marks)
    assert places == {1: 1, 2: 2, 3: 3, 4: 4, 5: 5, 6: 6}
