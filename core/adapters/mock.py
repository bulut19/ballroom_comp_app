"""Mock source for the demo.

Two halves, kept apart on purpose:

1. MockScorer: stands in for the platform's tabulator. It writes an O2CM-style export into
   the mock_source_* tables: per-judge callback marks ('X'), per-judge final placements, and
   the *published* recalls and official places (single-dance Skating System, rules 5 to 8).
   Scripted outcomes keep the demo persona consistent with PROJECT-NOTES section 6.

2. MockAdapter: reads the mock_source_* tables and maps them into the canonical schema
   (rounds, judges, event_judges, callback_marks, round_results, final_marks, final_results)
   by comp code, event title, round title, couple number and judge number. Nothing is linked
   by name. Swapping in a real O2CM/BCE adapter means replacing this half only.
"""
from __future__ import annotations

import random
import sqlite3

from core import notify
from core.adapters.base import DataSource

ROUND_TITLES = {"Quarterfinal": "Quarter-Final", "Semifinal": "Semi-Final", "Final": "Final", "First Round": "1st Round"}
CANONICAL_ROUND = {v: k for k, v in ROUND_TITLES.items()}
BUCKET = {"Quarterfinal": "quarterfinal", "Semifinal": "semifinal", "First Round": "no_callback"}


# ---------------------------------------------------------------------------
# Skating System (single dance) -- used only by the simulated tabulator
# ---------------------------------------------------------------------------

def skating_places(marks: dict[int, list[int]]) -> dict[int, int]:
    """Official places for one single-dance final from per-judge placements (rules 5-8)."""
    n_judges = len(next(iter(marks.values())))
    majority = n_judges // 2 + 1
    n = len(marks)
    remaining = set(marks)
    places: dict[int, int] = {}
    place = 1
    while remaining:
        for col in range(place, n + 1):
            counts = {c: sum(m <= col for m in marks[c]) for c in remaining}
            cands = [c for c in remaining if counts[c] >= majority]
            if cands:
                break

        def tiebreak(c, col=col):
            key = []
            for k in range(col, n + 1):
                key += [-sum(m <= k for m in marks[c]), sum(m for m in marks[c] if m <= k)]
            return key

        best = sorted(cands, key=tiebreak)[0]
        places[best] = place
        remaining.discard(best)
        place += 1
    return places


# ---------------------------------------------------------------------------
# MockScorer: writes the source export
# ---------------------------------------------------------------------------

class MockScorer:
    """Simulated tabulator output. scripts maps (event_title, round_title_canonical, couple_no) to
    either a list of per-judge recall booleans (callback rounds) or of per-judge placements (finals),
    and (event_title, 'place', couple_no) to a target official place."""

    def __init__(self, scripts: dict | None = None, seed: int = 286, bias: dict | None = None,
                 style_of: dict | None = None):
        self.scripts = scripts or {}
        self.seed = seed
        self.bias = bias or {}            # couple number -> {style: skill bonus}
        self.style_of = style_of or {}    # event title -> style name

    @staticmethod
    def _comp_code(conn, comp_id):
        return conn.execute("SELECT source_id FROM competitions WHERE comp_id=?", (comp_id,)).fetchone()[0]

    def participants(self, conn, round_id: int) -> list[int]:
        """Couple numbers dancing this round: all complete entries for the first round, otherwise the
        couples the source published as recalled from the previous round."""
        r = conn.execute("SELECT * FROM rounds WHERE round_id=?", (round_id,)).fetchone()
        ev = conn.execute("SELECT comp_id, name, is_solo_proficiency FROM events WHERE event_id=?",
                          (r["event_id"],)).fetchone()
        if r["sequence"] == 1:
            q = ("SELECT couple_number FROM entries WHERE event_id=? AND status NOT IN ('scratched','tba') "
                 "AND couple_number IS NOT NULL" + ("" if ev["is_solo_proficiency"] else " AND follow_registration_id IS NOT NULL"))
            return sorted(x[0] for x in conn.execute(q, (r["event_id"],)))
        prev = conn.execute("SELECT name FROM rounds WHERE event_id=? AND sequence=?",
                            (r["event_id"], r["sequence"] - 1)).fetchone()[0]
        return sorted(x[0] for x in conn.execute(
            "SELECT couple_no FROM mock_source_summary WHERE comp_code=? AND event_title=? AND round_title=? AND recalled=1",
            (self._comp_code(conn, ev["comp_id"]), ev["name"], ROUND_TITLES[prev])))

    def post_round(self, conn: sqlite3.Connection, round_id: int, posted_at: str, n_judges: int = 7) -> int:
        """Write the export rows for one round. Returns the number of couples."""
        r = conn.execute("SELECT * FROM rounds WHERE round_id=?", (round_id,)).fetchone()
        ev = conn.execute("SELECT comp_id, name FROM events WHERE event_id=?", (r["event_id"],)).fetchone()
        code, title, rtitle = self._comp_code(conn, ev["comp_id"]), ev["name"], ROUND_TITLES[r["name"]]
        if conn.execute("SELECT 1 FROM mock_source_summary WHERE comp_code=? AND event_title=? AND round_title=? LIMIT 1",
                        (code, title, rtitle)).fetchone():
            return 0
        couples = self.participants(conn, round_id)
        if not couples:
            return 0
        rnd = random.Random(f"{self.seed}:{title}:{r['name']}")
        style = self.style_of.get(title)
        skill = {c: 10.0 - 10.0 * i / max(len(couples), 1) + rnd.uniform(-0.8, 0.8)
                 + self.bias.get(c, {}).get(style, 0.0)
                 for i, c in enumerate(rnd.sample(couples, len(couples)))}
        if r["name"] == "Final":
            rows = self._final(couples, skill, title, n_judges, rnd)
            for c, (marks, place) in rows.items():
                for j, m in enumerate(marks, 1):
                    conn.execute("INSERT INTO mock_source_marks(comp_code, event_title, round_title, couple_no, judge_no, mark, posted_at)"
                                 " VALUES (?,?,?,?,?,?,?)", (code, title, rtitle, c, j, str(m), posted_at))
                conn.execute("INSERT INTO mock_source_summary VALUES (?,?,?,?,NULL,NULL,?,?)",
                             (code, title, rtitle, c, place, posted_at))
            return len(couples)
        nxt = conn.execute("SELECT name FROM rounds WHERE event_id=? AND sequence=?", (r["event_id"], r["sequence"] + 1)).fetchone()
        k = min({"Final": 6, "Semifinal": 12, "Quarterfinal": 24}.get(nxt[0] if nxt else "Final", 6), len(couples) - 1)
        recalls = {c: [False] * n_judges for c in couples}
        for j in range(n_judges):
            order = sorted(couples, key=lambda c: -(skill[c] + rnd.gauss(0, 0.7)))
            forced = {c: self.scripts[(title, r["name"], c)][j] for c in couples if (title, r["name"], c) in self.scripts}
            picked = [c for c in order if forced.get(c, True)]
            picked = [c for c in picked if forced.get(c) is True] + [c for c in picked if c not in forced]
            for c in picked[:k]:
                recalls[c][j] = True
        totals = {c: sum(v) for c, v in recalls.items()}
        ranked = sorted(couples, key=lambda c: (-totals[c], -skill[c]))
        cutoff = totals[ranked[k - 1]] if k > 0 else 99
        for c in couples:
            for j, v in enumerate(recalls[c], 1):
                conn.execute("INSERT INTO mock_source_marks(comp_code, event_title, round_title, couple_no, judge_no, mark, posted_at)"
                             " VALUES (?,?,?,?,?,?,?)", (code, title, rtitle, c, j, "X" if v else "", posted_at))
            # Published recall: everyone at or above the cutoff (ties at the cut all advance).
            conn.execute("INSERT INTO mock_source_summary VALUES (?,?,?,?,?,?,NULL,?)",
                         (code, title, rtitle, c, totals[c], int(totals[c] >= cutoff), posted_at))
        return len(couples)

    def _final(self, couples, skill, title, n_judges, rnd) -> dict[int, tuple[list[int], int]]:
        n = len(couples)
        target = {c: self.scripts[(title, "place", c)] for c in couples if (title, "place", c) in self.scripts}
        fixed = {c: self.scripts[(title, "Final", c)] for c in couples if (title, "Final", c) in self.scripts}
        for attempt in range(400):
            marks = {c: [0] * n_judges for c in couples}
            for j in range(n_judges):
                free = [c for c in couples if c not in fixed]
                order = sorted(free, key=lambda c: -(skill[c] + rnd.gauss(0, 1.2 + attempt * 0.01)))
                taken = {fixed[c][j] for c in fixed}
                slots = [p for p in range(1, n + 1) if p not in taken]
                for c, p in zip(order, slots):
                    marks[c][j] = p
                for c in fixed:
                    marks[c][j] = fixed[c][j]
            places = skating_places(marks)
            if all(places[c] == t for c, t in target.items()):
                return {c: (marks[c], places[c]) for c in couples}
        raise RuntimeError(f"Could not satisfy scripted final for {title}")


# ---------------------------------------------------------------------------
# MockAdapter: source export -> canonical schema
# ---------------------------------------------------------------------------

class MockAdapter(DataSource):
    name = "mock"
    capabilities = {"results": True, "callback_marks": True, "final_marks": True, "judge_names": True,
                    "live_timing": False, "registrations": False}

    def import_results(self, conn: sqlite3.Connection, comp_id: int, notify_dancers: bool = True) -> dict:
        code = conn.execute("SELECT source_id FROM competitions WHERE comp_id=?", (comp_id,)).fetchone()[0]
        # Judges: labels J1..Jn with names from the source.
        for jno, jname in conn.execute("SELECT judge_no, judge_name FROM mock_source_judges WHERE comp_code=?", (code,)).fetchall():
            row = conn.execute("SELECT judge_id FROM judges WHERE comp_id=? AND label=?", (comp_id, f"J{jno}")).fetchone()
            if row:
                conn.execute("UPDATE judges SET full_name=?, source_system='mock', source_id=? WHERE judge_id=?",
                             (jname, f"{code}:J{jno}", row[0]))
            else:
                conn.execute("INSERT INTO judges(comp_id, label, full_name, source_id) VALUES (?,?,?,?)",
                             (comp_id, f"J{jno}", jname, f"{code}:J{jno}"))
        rounds_done = 0
        posted = conn.execute(
            "SELECT DISTINCT event_title, round_title, MIN(posted_at) FROM mock_source_summary WHERE comp_code=? "
            "GROUP BY event_title, round_title ORDER BY MIN(posted_at)", (code,)).fetchall()
        for title, rtitle, posted_at in posted:
            ev = conn.execute("SELECT event_id FROM events WHERE comp_id=? AND name=?", (comp_id, title)).fetchone()
            if not ev:
                continue
            event_id = ev[0]
            rname = CANONICAL_ROUND[rtitle]
            rnd = conn.execute("SELECT round_id, sequence FROM rounds WHERE event_id=? AND name=?", (event_id, rname)).fetchone()
            if not rnd:
                seq = conn.execute("SELECT COALESCE(MAX(sequence),0)+1 FROM rounds WHERE event_id=?", (event_id,)).fetchone()[0]
                rid = conn.execute("INSERT INTO rounds(event_id, name, sequence, source_id) VALUES (?,?,?,?)",
                                   (event_id, rname, seq, f"{code}:{title}:{rtitle}")).lastrowid
            else:
                rid = rnd[0]
            if conn.execute("SELECT 1 FROM round_results WHERE round_id=? LIMIT 1", (rid,)).fetchone() or \
                    conn.execute("SELECT 1 FROM final_marks WHERE round_id=? LIMIT 1", (rid,)).fetchone():
                continue
            self._import_round(conn, comp_id, code, event_id, rid, rname, title, rtitle, posted_at, notify_dancers)
            rounds_done += 1
        return {"rounds": rounds_done}

    def _entry(self, conn, event_id, couple_no):
        r = conn.execute("SELECT entry_id FROM entries WHERE event_id=? AND couple_number=? AND status NOT IN ('scratched','tba')",
                         (event_id, couple_no)).fetchone()
        return r[0] if r else None

    def _import_round(self, conn, comp_id, code, event_id, round_id, rname, title, rtitle, posted_at, notify_dancers):
        judges = {}
        for jno, in conn.execute("SELECT DISTINCT judge_no FROM mock_source_marks WHERE comp_code=? AND event_title=? AND round_title=?",
                                 (code, title, rtitle)).fetchall():
            judges[jno] = conn.execute("SELECT judge_id FROM judges WHERE comp_id=? AND label=?", (comp_id, f"J{jno}")).fetchone()[0]
            conn.execute("INSERT INTO event_judges(event_id, round_id, judge_id) VALUES (?,?,?)", (event_id, round_id, judges[jno]))
        marks = conn.execute("SELECT couple_no, judge_no, mark FROM mock_source_marks WHERE comp_code=? AND event_title=? AND round_title=?",
                             (code, title, rtitle)).fetchall()
        summary = {r["couple_no"]: dict(r) for r in conn.execute(
            "SELECT * FROM mock_source_summary WHERE comp_code=? AND event_title=? AND round_title=?", (code, title, rtitle))}
        entry_of = {c: self._entry(conn, event_id, c) for c in summary}
        for c, jno, mark in marks:
            e = entry_of.get(c)
            if not e:
                continue
            if rname == "Final":
                conn.execute("INSERT OR REPLACE INTO final_marks(round_id, entry_id, judge_id, placement_given, source_id) VALUES (?,?,?,?,?)",
                             (round_id, e, judges[jno], int(mark), f"{code}:{title}:{rtitle}:{c}:{jno}"))
            else:
                conn.execute("INSERT OR REPLACE INTO callback_marks(round_id, entry_id, judge_id, marked, source_id) VALUES (?,?,?,?,?)",
                             (round_id, e, judges[jno], int(mark == "X"), f"{code}:{title}:{rtitle}:{c}:{jno}"))
        # Field size = couples in the event's largest round.
        first = conn.execute("SELECT round_id FROM rounds WHERE event_id=? ORDER BY sequence LIMIT 1", (event_id,)).fetchone()[0]
        first_round_title = ROUND_TITLES[conn.execute("SELECT name FROM rounds WHERE round_id=?", (first,)).fetchone()[0]]
        field = conn.execute("SELECT COUNT(*) FROM mock_source_summary WHERE comp_code=? AND event_title=? AND round_title=?",
                             (code, title, first_round_title)).fetchone()[0] or len(summary)
        label = conn.execute("SELECT l.name || ' ' || s.name || ' ' || d.name FROM events e JOIN levels l USING(level_id) "
                             "JOIN styles s USING(style_id) JOIN dances d USING(dance_id) WHERE e.event_id=?", (event_id,)).fetchone()[0]
        n_j = len(judges)
        for c, srow in summary.items():
            e = entry_of.get(c)
            if not e:
                continue
            if rname == "Final":
                place = srow["place"]
                bucket = {1: "1st", 2: "2nd", 3: "3rd"}.get(place, "final")
                conn.execute("INSERT OR REPLACE INTO final_results(entry_id, event_id, final_place, field_size, round_reached, "
                             "placement_bucket, posted_at, source_id) VALUES (?,?,?,?, 'Final', ?,?,?)",
                             (e, event_id, place, field, bucket, posted_at, f"{code}:{title}:{c}"))
                suffix = "th" if 10 <= place % 100 <= 20 else {1: "st", 2: "nd", 3: "rd"}.get(place % 10, "th")
                text = (f"{label} final: you placed {place}{suffix} of {len(summary)} ({field} couples entered). "
                        "Official place as published.")
            else:
                conn.execute("INSERT OR REPLACE INTO round_results(round_id, entry_id, total_marks, advanced, posted_at, source_id) "
                             "VALUES (?,?,?,?,?,?)", (round_id, e, srow["total"], srow["recalled"], posted_at, f"{code}:{title}:{rtitle}:{c}"))
                if not srow["recalled"]:
                    conn.execute("INSERT OR REPLACE INTO final_results(entry_id, event_id, final_place, field_size, round_reached, "
                                 "placement_bucket, posted_at, source_id) VALUES (?,?,NULL,?,?,?,?,?)",
                                 (e, event_id, field, rname, BUCKET.get(rname, "no_callback"), posted_at, f"{code}:{title}:{c}"))
                if srow["recalled"]:
                    text = f"{label} {rname.lower()}: you advanced with {srow['total']} of {n_j} judge callbacks."
                else:
                    text = f"{label} {rname.lower()}: not recalled ({srow['total']} of {n_j} judge callbacks)."
            if notify_dancers:
                for (pid,) in conn.execute(
                        "SELECT r.profile_id FROM entries en JOIN registrations r ON r.registration_id IN "
                        "(en.lead_registration_id, en.follow_registration_id) WHERE en.entry_id=? AND r.profile_id IS NOT NULL", (e,)):
                    notify.create(conn, pid, "round_posted", "Round posted", text, event_id=event_id, comp_id=comp_id)


def write_judges(conn: sqlite3.Connection, comp_id: int) -> None:
    """Source-side judge legend (numbers + names) for a comp, from the comp's judge list."""
    code = conn.execute("SELECT source_id FROM competitions WHERE comp_id=?", (comp_id,)).fetchone()[0]
    for label, name in conn.execute("SELECT label, full_name FROM judges WHERE comp_id=? ORDER BY judge_id", (comp_id,)).fetchall():
        conn.execute("INSERT OR IGNORE INTO mock_source_judges VALUES (?,?,?)", (code, int(label[1:]), name))
