"""Profile metrics (PROJECT-NOTES section 5). Home and Profile both call these, so the
counters on the two screens can never disagree. No percentile or derived score: raw
official places and counts only.
"""
from __future__ import annotations

import sqlite3

from core import clock


ALL_SEASONS = "All seasons"


def _season_bounds(conn: sqlite3.Connection, season: str | None):
    if season == ALL_SEASONS:
        return "0000-01-01", "9999-12-31", ALL_SEASONS
    if season:
        start_year = int(season[:4])
        return f"{start_year}-08-01", f"{start_year + 1}-07-31", season
    s, e, label = clock.season_of(clock.today(conn))
    return s.isoformat(), e.isoformat(), label


def season_counters(conn: sqlite3.Connection, profile_id: int, season: str | None = None) -> dict:
    """Comps, events, finals and podiums for one season.

    - comps: competitions in the season that have started (live or past) where the dancer has
      at least one non-scratched entry.
    - events: those non-scratched entries.
    - finals: entries with a published official place in a final.
    - podiums: finals with an official place of 1 to 3.
    """
    start, end, label = _season_bounds(conn, season)
    today = clock.today(conn).isoformat()
    base = """
        FROM entries e
        JOIN events ev ON ev.event_id = e.event_id
        JOIN competitions c ON c.comp_id = ev.comp_id
        JOIN registrations r ON r.registration_id IN (e.lead_registration_id, e.follow_registration_id)
        WHERE r.profile_id = :pid
          AND e.status != 'scratched'
          AND c.start_date BETWEEN :start AND :end
          AND c.start_date <= :today
    """
    params = {"pid": profile_id, "start": start, "end": end, "today": today}
    comps = conn.execute("SELECT COUNT(DISTINCT c.comp_id) " + base, params).fetchone()[0]
    events = conn.execute("SELECT COUNT(DISTINCT e.entry_id) " + base, params).fetchone()[0]
    finals = conn.execute(
        "SELECT COUNT(DISTINCT e.entry_id) " + base.replace(
            "WHERE r.profile_id", "JOIN final_results fr ON fr.entry_id = e.entry_id WHERE r.profile_id")
        + " AND fr.round_reached = 'Final' AND fr.final_place IS NOT NULL", params).fetchone()[0]
    podiums = conn.execute(
        "SELECT COUNT(DISTINCT e.entry_id) " + base.replace(
            "WHERE r.profile_id", "JOIN final_results fr ON fr.entry_id = e.entry_id WHERE r.profile_id")
        + " AND fr.round_reached = 'Final' AND fr.final_place BETWEEN 1 AND 3", params).fetchone()[0]
    return {"season": label, "comps": comps, "events": events, "finals": finals, "podiums": podiums}


# ---------------------------------------------------------------------------
# Season Progress chart, placement table, recent competitions (screen 10)
# ---------------------------------------------------------------------------

BUCKET_COLUMNS = [("1st", "1st"), ("2nd", "2nd"), ("3rd", "3rd"), ("final", "Final"),
                  ("semifinal", "Semi"), ("quarterfinal", "Qtr")]

_MY_RESULTS = """
    SELECT fr.*, c.comp_id, c.name AS comp_name, c.start_date, s.name AS style, l.name AS level, d.name AS dance
    FROM final_results fr
    JOIN entries en ON en.entry_id = fr.entry_id
    JOIN events ev ON ev.event_id = fr.event_id
    JOIN competitions c ON c.comp_id = ev.comp_id
    JOIN styles s ON s.style_id = ev.style_id JOIN levels l ON l.level_id = ev.level_id JOIN dances d ON d.dance_id = ev.dance_id
    JOIN registrations r ON r.registration_id IN (en.lead_registration_id, en.follow_registration_id)
    WHERE r.profile_id = :pid AND ev.is_solo_proficiency = 0 AND c.start_date BETWEEN :start AND :end
"""


def seasons(conn, profile_id: int) -> list[str]:
    """Seasons with any registration for this dancer, newest first (always includes the current one).
    The profile adds an "All seasons" option on top of these."""
    labels = {clock.season_of(clock.today(conn))[2]}
    for (d,) in conn.execute("SELECT c.start_date FROM registrations r JOIN competitions c USING(comp_id) WHERE r.profile_id=?",
                             (profile_id,)):
        labels.add(clock.season_of(clock.parse(d).date())[2])
    return sorted(labels, reverse=True)


def _rows(conn, profile_id, season):
    start, end, _ = _season_bounds(conn, season)
    return [dict(r) for r in conn.execute(_MY_RESULTS, {"pid": profile_id, "start": start, "end": end})]


def filter_options(conn, profile_id: int, season: str | None = None) -> list[tuple[str, str, str]]:
    """(style, level, dance) combinations with results this season, most finals first."""
    counts: dict = {}
    for r in _rows(conn, profile_id, season):
        k = (r["style"], r["level"], r["dance"])
        counts[k] = counts.get(k, 0) + (10 if r["round_reached"] == "Final" else 1)
    return sorted(counts, key=lambda k: -counts[k])


def chart_points(conn, profile_id: int, style: str, level: str, dance: str, season: str | None = None) -> list[dict]:
    """One point per FINAL (official place), x = comp date, labeled with field size. No percentile."""
    out = []
    for r in _rows(conn, profile_id, season):
        if (r["style"], r["level"], r["dance"]) != (style, level, dance):
            continue
        if r["round_reached"] != "Final" or not r["final_place"]:
            continue
        p = r["final_place"]
        suffix = "th" if 10 <= p % 100 <= 20 else {1: "st", 2: "nd", 3: "rd"}.get(p % 10, "th")
        out.append({"comp_id": r["comp_id"], "comp": r["comp_name"], "date": r["start_date"], "place": p,
                    "field_size": r["field_size"], "label": f"{p}{suffix} of {r['field_size']}", "event_id": r["event_id"]})
    out.sort(key=lambda x: x["date"])
    return out


def placement_table(conn, profile_id: int, style: str, level: str, dance: str, season: str | None = None) -> dict:
    """Rows = competitions, columns = 1st, 2nd, 3rd, Final (4th or lower), Semi, Qtr."""
    rows: dict = {}
    for r in _rows(conn, profile_id, season):
        if (r["style"], r["level"], r["dance"]) != (style, level, dance):
            continue
        row = rows.setdefault(r["comp_id"], {"comp_id": r["comp_id"], "comp": r["comp_name"], "date": r["start_date"],
                                             **{k: 0 for k, _ in BUCKET_COLUMNS}})
        if r["placement_bucket"] in row:
            row[r["placement_bucket"]] += 1
    ordered = sorted(rows.values(), key=lambda x: x["date"])
    total = {k: sum(r[k] for r in ordered) for k, _ in BUCKET_COLUMNS}
    return {"columns": BUCKET_COLUMNS, "rows": ordered, "total": total}


def recent_comps(conn, profile_id: int, season: str | None = None) -> list[dict]:
    """Competitions the dancer entered that have started (live or past), newest first. No overall placement."""
    today = clock.today(conn).isoformat()
    q = """
        SELECT c.comp_id, c.name, c.start_date, c.end_date, COUNT(DISTINCT en.entry_id) AS events
        FROM registrations r JOIN competitions c USING(comp_id)
        JOIN entries en ON r.registration_id IN (en.lead_registration_id, en.follow_registration_id) AND en.status != 'scratched'
        WHERE r.profile_id = ? AND c.start_date <= ?
    """
    args: list = [profile_id, today]
    if season:
        start, end, _ = _season_bounds(conn, season)
        q += " AND c.start_date BETWEEN ? AND ?"
        args += [start, end]
    return [dict(r) for r in conn.execute(q + " GROUP BY c.comp_id ORDER BY c.start_date DESC", args)]


# ---------------------------------------------------------------------------
# Level progression and season results (screen 10, all seasons)
# ---------------------------------------------------------------------------

LEVEL_ORDER = ["Newcomer", "Bronze", "Silver", "Gold", "Novice", "Pre-Champ", "Championship"]
STYLE_ORDER = ["Latin", "Smooth", "Rhythm", "Standard", "Country Western", "Night Club"]


def level_history(conn, profile_id: int) -> list[dict]:
    """One row per competition the dancer has danced (started comps only): the levels they entered in
    each style there (from their actual entries, so a registration level with no entries is ignored)."""
    today = clock.today(conn).isoformat()
    rows = conn.execute(
        """
        SELECT c.comp_id, c.name, c.start_date, s.name AS style, l.name AS level
        FROM registrations r JOIN competitions c USING(comp_id)
        JOIN entries en ON (en.lead_registration_id = r.registration_id OR en.follow_registration_id = r.registration_id)
        JOIN events ev ON ev.event_id = en.event_id JOIN styles s ON s.style_id = ev.style_id
        JOIN levels l ON l.level_id = ev.level_id
        WHERE r.profile_id = ? AND en.status != 'scratched' AND c.start_date <= ?
        GROUP BY c.comp_id, s.name, l.name ORDER BY c.start_date
        """, (profile_id, today)).fetchall()
    comps: dict = {}
    for comp_id, name, start, style, level in rows:
        d = comps.setdefault(comp_id, {"comp_id": comp_id, "comp": name, "date": start,
                                       "season": clock.season_of(clock.parse(start).date())[2], "levels": {}})
        d["levels"].setdefault(style, []).append(level)
    for d in comps.values():
        for style in d["levels"]:
            d["levels"][style] = sorted(set(d["levels"][style]), key=LEVEL_ORDER.index)
    return sorted(comps.values(), key=lambda d: d["date"])


def levels_by_season(conn, profile_id: int) -> dict:
    """{"styles": [...], "rows": [{"season", style: "Bronze/Silver" or ""}]} newest season first."""
    hist = level_history(conn, profile_id)
    styles = [s for s in STYLE_ORDER if any(s in h["levels"] for h in hist)]
    seasons: dict = {}
    for h in hist:
        row = seasons.setdefault(h["season"], {})
        for s, lv in h["levels"].items():
            row.setdefault(s, set()).update(lv)
    rows = []
    for season in sorted(seasons, reverse=True):
        r = {"season": season}
        for s in styles:
            names = sorted(seasons[season].get(s, set()), key=LEVEL_ORDER.index)
            r[s] = "/".join(names)
        rows.append(r)
    return {"styles": styles, "rows": rows}


def progression_points(conn, profile_id: int, style: str) -> list[dict]:
    """Highest level danced in one style at each comp, oldest first (for the step chart)."""
    out = []
    for h in level_history(conn, profile_id):
        lv = h["levels"].get(style)
        if lv:
            out.append({"comp": h["comp"], "date": h["date"], "rank": LEVEL_ORDER.index(lv[-1]) + 1,
                        "label": "/".join(lv)})
    return out


def season_results(conn, profile_id: int, season: str | None = None) -> list[dict]:
    """Every entry of the dancer in the season, grouped by comp (newest first), finals or not."""
    from core import results

    start, end, _ = _season_bounds(conn, season)
    today = clock.today(conn).isoformat()
    groups: dict = {}
    for comp_id, name, cdate, entry in [(r[0], r[1], r[2], r[3:]) for r in conn.execute(
            """
            SELECT DISTINCT c.comp_id, c.name, c.start_date, en.entry_id
            FROM registrations r JOIN competitions c USING(comp_id)
            JOIN entries en ON (en.lead_registration_id = r.registration_id OR en.follow_registration_id = r.registration_id)
            WHERE r.profile_id = ? AND en.status != 'scratched' AND c.start_date BETWEEN ? AND ? AND c.start_date <= ?
            """, (profile_id, start, end, today))]:
        e = conn.execute("SELECT * FROM entries WHERE entry_id=?", (entry[0],)).fetchone()
        g = groups.setdefault(comp_id, {"comp_id": comp_id, "comp": name, "date": cdate, "rows": []})
        g["rows"].append(results.entry_summary(conn, e))
    for g in groups.values():
        g["rows"].sort(key=lambda r: (r["status"] == "pending", r["sort"]))
    return sorted(groups.values(), key=lambda g: g["date"], reverse=True)
