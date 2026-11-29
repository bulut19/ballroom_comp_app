"""Simulated clock.

All "now" calls in the app go through get_now(). In demo stage A (pre-comp) it is real
time. In stages B and C (comp day) it is the simulated clock stored in demo_state, so the
live comp is "today" no matter when the demo runs. Nothing about dates is hard-coded.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta

ISO = "%Y-%m-%dT%H:%M:%S"


def real_now() -> datetime:
    return datetime.now().replace(microsecond=0)


def get_now(conn=None) -> datetime:
    """Current demo time. Reads demo_state when a stage other than A is active."""
    from core import db  # local import to avoid a cycle

    own = conn is None
    conn = conn or db.connect()
    try:
        state = dict(conn.execute("SELECT key, value FROM demo_state").fetchall())
    except Exception:  # table missing (fresh file): fall back to real time
        state = {}
    finally:
        if own:
            conn.close()
    if state.get("stage", "A") != "A" and state.get("sim_clock"):
        return datetime.strptime(state["sim_clock"], ISO)
    return real_now()


def today(conn=None) -> date:
    return get_now(conn).date()


def to_iso(dt: datetime) -> str:
    return dt.replace(microsecond=0).strftime(ISO)


def parse(ts: str | None) -> datetime | None:
    if not ts:
        return None
    if len(ts) == 10:
        return datetime.strptime(ts, "%Y-%m-%d")
    return datetime.strptime(ts[:19], ISO)


def season_of(d: date) -> tuple[date, date, str]:
    """Collegiate season runs Aug 1 to Jul 31. Returns (start, end, label like '2026–27')."""
    start_year = d.year if d.month >= 8 else d.year - 1
    start = date(start_year, 8, 1)
    end = date(start_year + 1, 7, 31)
    return start, end, f"{start_year}–{str(start_year + 1)[-2:]}"


def days_from_today(n: int, base: date | None = None) -> date:
    return (base or real_now().date()) + timedelta(days=n)
