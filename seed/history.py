"""Past results for three seasons (PROJECT-NOTES sections 5, 6 and 12).

Every past comp is filled from the careers model (seed/careers.py): couples attend by comp size
(small comps mostly start at finals; large championships open popular events with 40+ couples in a
first round), enter every dance at their level(s) in each style the comp offers, and some add Solo
Proficiency. The demo personas (seed/personas.py) attend their listed comps. All results go through
the mock tabulator + MockAdapter, so every number on a profile is computed from canonical rows.

Maya (persona 2) stays scripted this season. Hand count for Maya, this season:
- before Lone Star results: 3 comps, 14 events, 2 finals (Silver Latin Cha Cha 5th of 9 at Autumn,
  4th of 11 at Hill Country), 0 podiums;
- after Lone Star finals post (stage C, canonical entries): 4 comps, 18 events, 3 finals, 1 podium.
Last season she danced Bronze as a freshman (Prairie, Big Bend, Ozark, and Spring Bluebonnet, whose
registration is NOT linked to her profile: she claims it by registration ID plus a verification code).
"""
from __future__ import annotations

import json
import random
from datetime import date, datetime, time, timedelta

from core import clock, schedule
from core import registration as reg
from core.adapters import mock
from core.claims import claim_code  # noqa: F401  (re-exported for tests)
from seed.careers import LEVELS, Couple
from seed.personas import PERSONAS

# (style, level, dance, couples entered, Maya's outcome)
#   outcome: ("out", round name) or ("place", official place)
PAST = {
    "gulf_coast": [
        ("Latin", "Silver", "Cha Cha", 14, ("out", "Semifinal")),
        ("Latin", "Silver", "Rumba", 13, ("out", "Quarterfinal")),
        ("Smooth", "Silver", "Waltz", 10, ("out", "Semifinal")),
        ("Rhythm", "Bronze", "Swing", 9, ("out", "Semifinal")),
    ],
    "autumn": [
        ("Latin", "Silver", "Cha Cha", 9, ("place", 5)),
        ("Latin", "Silver", "Rumba", 12, ("out", "Semifinal")),
        ("Smooth", "Silver", "Tango", 10, ("out", "Semifinal")),
        ("Standard", "Silver", "Waltz", 13, ("out", "Quarterfinal")),
        ("Rhythm", "Bronze", "Cha Cha", 8, ("out", "Semifinal")),
    ],
    "hill_country": [
        ("Latin", "Silver", "Cha Cha", 11, ("place", 4)),
        ("Latin", "Silver", "Samba", 10, ("out", "Semifinal")),
        ("Smooth", "Silver", "Foxtrot", 13, ("out", "Quarterfinal")),
        ("Standard", "Silver", "Quickstep", 9, ("out", "Semifinal")),
        ("Rhythm", "Bronze", "Rumba", 8, ("out", "Semifinal")),
    ],
    "bluebonnet": [
        ("Latin", "Bronze", "Cha Cha", 10, ("place", 2)),
        ("Latin", "Bronze", "Rumba", 9, ("out", "Semifinal")),
        ("Smooth", "Bronze", "Waltz", 7, ("place", 4)),
    ],
}
UNCLAIMED = {"bluebonnet"}  # Maya's registration here is not linked to her profile
# Maya's freshman season (last season): Bronze full sets at three comps (career-style entries).
MAYA_FRESHMAN = {"comps": ["prairie", "big_bend", "ozark"],
                 "levels": {"Latin": "Bronze", "Smooth": "Bronze", "Rhythm": "Bronze", "Standard": "Bronze"},
                 "bias": {"Latin": 1.5, "Smooth": 1.0}}

ATTEND = {"small": 0.05, "medium": 0.40, "large": 0.95}
HOST_BONUS = {"small": 0.08, "medium": 0.25, "large": 0.0}
JUDGES = {"small": 5, "medium": 5, "large": 7}
SOLO_SHARE = 0.15
SOLO_LEVELS = ("Bronze", "Silver", "Gold")
SOLO_STYLES = ("Latin", "Smooth", "Rhythm", "Standard")


def outcome_scripts(title: str, couple_no: int, rounds: list[str], outcome: tuple, n_judges: int) -> dict:
    """Per-judge scripts that produce the outcome for one couple."""
    scripts = {}
    advance = [True] * (n_judges - 1) + [False]
    out = [j == 0 for j in range(n_judges)]  # 1 judge recalls: clearly below the cut
    for name in rounds:
        if name == "Final":
            scripts[(title, "place", couple_no)] = outcome[1]
        elif outcome[0] == "out" and name == outcome[1]:
            scripts[(title, name, couple_no)] = out
            break
        else:
            scripts[(title, name, couple_no)] = advance
    return scripts


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------

def _register(conn, pid: int, comp_id: int, role: str, levels: dict, when: datetime) -> str:
    existing = reg.registration_for(conn, pid, comp_id)
    if existing:
        merged = dict(existing["levels"])
        for s, v in levels.items():
            names = sorted(set(reg.level_list(merged, s)) | set([v] if isinstance(v, str) else v), key=LEVELS.index)
            merged[s] = names[0] if len(names) == 1 else names[-2:]
        try:
            merged = reg.normalize_levels(conn, merged)
        except reg.EntryError:
            merged = {**existing["levels"], **levels}
        conn.execute("UPDATE registrations SET levels_json=? WHERE registration_id=?",
                     (json.dumps(merged), existing["registration_id"]))
        return existing["registration_id"]
    rid = reg.register(conn, pid, comp_id, role, "Collegiate", levels, check_open=False)
    conn.execute("UPDATE registrations SET created_at=? WHERE registration_id=?", (clock.to_iso(when), rid))
    return rid


class CompContext:
    """Lookups for one comp: offered (style, level) -> couples events, and solo events by role."""

    def __init__(self, conn, comp_id: int):
        self.comp_id = comp_id
        self.couples: dict[tuple[str, str], list[int]] = {}
        self.solos: dict[tuple[str, str, str], list[int]] = {}
        self.style_of: dict[str, str] = {}
        self.dance_of: dict[int, str] = {}
        for eid, title, style, level, solo, role, dance in conn.execute(
                "SELECT e.event_id, e.name, s.name, l.name, e.is_solo_proficiency, e.role_restriction, d.name FROM events e "
                "JOIN styles s USING(style_id) JOIN levels l USING(level_id) JOIN dances d USING(dance_id) "
                "WHERE e.comp_id=? ORDER BY s.sort_order, l.level_rank, d.sort_order", (comp_id,)):
            self.style_of[title] = style
            self.dance_of[eid] = dance
            if solo:
                self.solos.setdefault((style, level, role), []).append(eid)
            else:
                self.couples.setdefault((style, level), []).append(eid)

    def offered(self, levels: dict) -> dict:
        """Keep only the styles and levels this comp offers."""
        out = {}
        for s, v in levels.items():
            names = [x for x in ([v] if isinstance(v, str) else v) if (s, x) in self.couples]
            if names:
                out[s] = names[0] if len(names) == 1 else names
        return out


def _back_number(conn, rid: str) -> int:
    return conn.execute("SELECT back_number FROM registrations WHERE registration_id=?", (rid,)).fetchone()[0]


def _insert_couple(conn, ctx: CompContext, lrid: str, frid: str, levels: dict, when: str) -> int:
    number = _back_number(conn, lrid)
    rows = [(eid, lrid, frid, number, "confirmed", when)
            for s, v in levels.items() for lv in ([v] if isinstance(v, str) else v)
            for eid in ctx.couples.get((s, lv), [])]
    conn.executemany("INSERT INTO entries(event_id, lead_registration_id, follow_registration_id, couple_number, status, "
                     "created_at) VALUES (?,?,?,?,?,?)", rows)
    return number


def _insert_solos(conn, ctx: CompContext, rid: str, role: str, levels: dict, styles, per_style: int,
                  rnd: random.Random, when: str) -> None:
    number = _back_number(conn, rid)
    restriction = "leader" if role == "lead" else "follower"
    for s in styles:
        for lv in reg.level_list(levels, s):
            events = ctx.solos.get((s, lv, restriction), [])
            chosen = events[:per_style] if per_style else rnd.sample(events, min(len(events), rnd.randint(1, 3)))
            conn.executemany("INSERT INTO entries(event_id, lead_registration_id, follow_registration_id, couple_number, "
                             "status, created_at) VALUES (?,?,NULL,?, 'confirmed', ?)",
                             [(eid, rid, number, when) for eid in chosen])


def _fit_field(conn, ctx: CompContext, event_id: int, keep: set[str], n_others: int, pool: list[tuple[int, int]],
               style: str, level: str, when: datetime) -> None:
    """Make exactly n_others couples (besides the scripted one) dance this event."""
    rows = conn.execute("SELECT entry_id, lead_registration_id FROM entries WHERE event_id=? AND follow_registration_id "
                        "IS NOT NULL", (event_id,)).fetchall()
    others = [r for r in rows if r[1] not in keep]
    if len(others) > n_others:
        rnd = random.Random(event_id)
        for r in rnd.sample(others, len(others) - n_others):
            conn.execute("DELETE FROM entries WHERE entry_id=?", (r[0],))
    count = min(len(others), n_others)
    while count < n_others and pool:
        lead, follow = pool.pop()
        lrid = _register(conn, lead, ctx.comp_id, "lead", {style: level}, when)
        frid = _register(conn, follow, ctx.comp_id, "follow", {style: level}, when)
        conn.execute("INSERT INTO entries(event_id, lead_registration_id, follow_registration_id, couple_number, status, "
                     "created_at) VALUES (?,?,?,?, 'confirmed', ?)",
                     (event_id, lrid, frid, _back_number(conn, lrid), clock.to_iso(when)))
        count += 1


# ---------------------------------------------------------------------------
# one past comp
# ---------------------------------------------------------------------------

def seed_past_comp(conn, rnd: random.Random, spec: dict, comp_id: int, couples: list[Couple], ids: dict,
                   special: set[int]) -> dict:
    comp = dict(conn.execute("SELECT * FROM competitions WHERE comp_id=?", (comp_id,)).fetchone())
    day = date.fromisoformat(comp["start_date"])
    when = datetime.combine(day - timedelta(days=10), time(20))
    stamp = clock.to_iso(when)
    ctx = CompContext(conn, comp_id)
    size = spec["size"]
    out: dict = {}
    bias: dict[int, dict] = {}          # couple (or solo dancer) number -> strength by style
    scripts: dict = {}
    dancers_here: set[int] = set()

    # 1. Background couples (career-based, full sets) and some solos.
    for c in couples:
        if c.lead in special or c.follow in special:
            continue
        p = ATTEND[size] + (HOST_BONUS[size] if c.school_id == comp["host_school_id"] else 0)
        if rnd.random() >= p:
            continue
        levels = ctx.offered(c.levels)
        if not levels:
            continue
        lrid = _register(conn, c.lead, comp_id, "lead", levels, when)
        frid = _register(conn, c.follow, comp_id, "follow", levels, when)
        _insert_couple(conn, ctx, lrid, frid, levels, stamp)
        dancers_here.update({c.lead, c.follow})
        for rid, role in ((lrid, "lead"), (frid, "follow")):
            if rnd.random() < SOLO_SHARE:
                solo_styles = [s for s in levels if s in SOLO_STYLES and
                               any(lv in SOLO_LEVELS for lv in reg.level_list(levels, s))]
                if solo_styles:
                    _insert_solos(conn, ctx, rid, role, levels, [rnd.choice(solo_styles)], 0, rnd, stamp)

    # 2. Personas (and Maya's freshman season) at their comps.
    runs = [(k, p, p["seasons"].get(spec["ago"], {})) for k, p in PERSONAS.items() if spec["key"] in p["comps"]]
    if spec["key"] in MAYA_FRESHMAN["comps"]:
        runs.append(("maya", {"role": "follow", "bias": MAYA_FRESHMAN["bias"]}, MAYA_FRESHMAN["levels"]))
    for key, p, season_levels in runs:
        me, partner = ids[key], ids["alex" if key == "maya" else f"{key}_partner"]
        solo_only = set(p.get("solo_only", []))
        couple_levels = ctx.offered({s: v for s, v in season_levels.items() if s not in solo_only})
        solo_levels = ctx.offered({s: v for s, v in season_levels.items() if s in solo_only})
        lead, follow = (partner, me) if p["role"] == "follow" else (me, partner)
        if couple_levels:
            lrid = _register(conn, lead, comp_id, "lead", couple_levels, when)
            frid = _register(conn, follow, comp_id, "follow", couple_levels, when)
            bias[_insert_couple(conn, ctx, lrid, frid, couple_levels, stamp)] = p["bias"]
        if solo_levels:
            rid = _register(conn, me, comp_id, p["role"], solo_levels, when)
            _insert_solos(conn, ctx, rid, p["role"], solo_levels, solo_levels, 2, rnd, stamp)
            bias[_back_number(conn, rid)] = p["bias"]
        dancers_here.update({me, partner})

    # 3. Maya's scripted events (exact field sizes for the profile story).
    if spec["key"] in PAST:
        events = PAST[spec["key"]]
        levels = {s: lv for s, lv, *_ in events}
        maya_rid = _register(conn, ids["maya"], comp_id, "follow", levels, when)
        alex_rid = _register(conn, ids["alex"], comp_id, "lead", levels, when)
        couple_no = _back_number(conn, alex_rid)
        keep = {alex_rid} | {r[0] for r in conn.execute(
            f"SELECT registration_id FROM registrations WHERE comp_id=? AND profile_id IN ({','.join('?' * len(special))})",
            (comp_id, *special))}
        idle = [c for c in couples if not ({c.lead, c.follow} & (dancers_here | special))]
        rnd.shuffle(idle)
        pool = [(c.lead, c.follow) for c in idle]
        for style, level, dance, n, outcome in events:
            eid = next(e for e in ctx.couples[(style, level)] if ctx.dance_of[e] == dance)
            conn.execute("INSERT INTO entries(event_id, lead_registration_id, follow_registration_id, couple_number, status, "
                         "created_at) VALUES (?,?,?,?, 'confirmed', ?)", (eid, alex_rid, maya_rid, couple_no, stamp))
            _fit_field(conn, ctx, eid, keep, n - 1, pool, style, level, when)
            title = conn.execute("SELECT name FROM events WHERE event_id=?", (eid,)).fetchone()[0]
            scripts.update(outcome_scripts(title, couple_no, schedule.round_names(n), outcome, JUDGES[size]))
        out["maya_rid"] = maya_rid

    # 4. Everyone pays (test mode).
    for (rid,) in conn.execute("SELECT registration_id FROM registrations WHERE comp_id=? AND status='pending'",
                               (comp_id,)).fetchall():
        reg.pay(conn, rid)

    # 5. Rounds by field size; the mock tabulator posts each round; the adapter imports them.
    mock.write_judges(conn, comp_id)
    scorer = mock.MockScorer(scripts, seed=comp_id, bias=bias, style_of=ctx.style_of)
    t = datetime.combine(day, time(9, 0))
    for eid, n in conn.execute(
            "SELECT e.event_id, COUNT(en.entry_id) FROM events e JOIN entries en ON en.event_id = e.event_id "
            "WHERE e.comp_id=? AND en.status != 'scratched' GROUP BY e.event_id ORDER BY e.event_id", (comp_id,)).fetchall():
        rids = [conn.execute("INSERT INTO rounds(event_id, name, sequence) VALUES (?,?,?)", (eid, name, seq)).lastrowid
                for seq, name in enumerate(schedule.round_names(n), 1)]
        for rid in rids:
            scorer.post_round(conn, rid, clock.to_iso(t), n_judges=JUDGES[size])
            t += timedelta(minutes=3)
    mock.MockAdapter().import_results(conn, comp_id, notify_dancers=False)

    if spec["key"] in UNCLAIMED and "maya_rid" in out:
        conn.execute("UPDATE registrations SET dancer_name_raw='Maya Chen', profile_id=NULL WHERE registration_id=?",
                     (out["maya_rid"],))
    return out


def seed_history(conn, rnd: random.Random, ids: dict, seasons: dict[int, list[Couple]], specs: list[dict]) -> dict:
    special = {ids["maya"], ids["alex"]} | {ids[k] for k in PERSONAS} | {ids[f"{k}_partner"] for k in PERSONAS}
    out = {}
    for spec in sorted([s for s in specs if s.get("ago") is not None], key=lambda s: s["start"]):
        out[spec["key"]] = seed_past_comp(conn, rnd, spec, ids[spec["key"]], seasons[spec["ago"]], ids, special)
    out["claimable_rid"] = out["bluebonnet"]["maya_rid"]
    return out
