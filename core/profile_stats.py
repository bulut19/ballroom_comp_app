"""Profile metrics (PROJECT-NOTES section 5). Home and Profile both call these, so the
counters on the two screens can never disagree. No percentile or derived score: raw
official places and counts only.
"""
from __future__ import annotations

import sqlite3

from core import clock


def _season_bounds(conn: sqlite3.Connection, season: str | None):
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
    - finals: entries whose published result reached the Final.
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
        + " AND fr.round_reached = 'Final'", params).fetchone()[0]
    podiums = conn.execute(
        "SELECT COUNT(DISTINCT e.entry_id) " + base.replace(
            "WHERE r.profile_id", "JOIN final_results fr ON fr.entry_id = e.entry_id WHERE r.profile_id")
        + " AND fr.round_reached = 'Final' AND fr.final_place BETWEEN 1 AND 3", params).fetchone()[0]
    return {"season": label, "comps": comps, "events": events, "finals": finals, "podiums": podiums}
