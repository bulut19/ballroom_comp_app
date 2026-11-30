"""SQLite connection helper and the data access contract (docs/BUILD_PLAN.md section 7).

Pages call only these functions. They return plain dicts / lists of dicts.
Logic lives in the core modules named in each section; this file is the contract pages use.
"""
from __future__ import annotations

import json
import os
import random
import re
import sqlite3
import string
import threading
from contextlib import contextmanager
from datetime import datetime, timedelta
from pathlib import Path

from core import clock

ROOT = Path(__file__).resolve().parent.parent
SCHEMA_PATH = Path(__file__).resolve().parent / "schema.sql"


# ---------------------------------------------------------------------------
# Which database file: shared demo, a private demo room, or a test file
# ---------------------------------------------------------------------------
ROOM_RE = re.compile(r"^[a-z0-9]{4,16}$")
_room_provider = None          # set by the app: returns the current session's room code or None
_build_locks: dict[str, threading.Lock] = {}
_locks_guard = threading.Lock()


def set_room_provider(fn) -> None:
    """The app registers a function that returns the current browser session's room (or None)."""
    global _room_provider
    _room_provider = fn


def valid_room(code: str | None) -> str | None:
    code = (code or "").strip().lower()
    return code if ROOM_RE.match(code) else None


def new_room_code() -> str:
    return "".join(random.choices(string.ascii_lowercase + string.digits, k=6))


def room_path(room: str) -> Path:
    return ROOT / "data" / "rooms" / f"{room}.db"


def db_path() -> Path:
    """Tests set BALLROOM_DB; a private demo room uses data/rooms/<code>.db; otherwise the shared
    demo database data/ballroom.db. Rooms let several people demo at once without affecting each other."""
    if os.environ.get("BALLROOM_DB"):
        return Path(os.environ["BALLROOM_DB"])
    room = valid_room(_room_provider()) if _room_provider else None
    return room_path(room) if room else ROOT / "data" / "ballroom.db"


def build_lock(path: Path) -> threading.Lock:
    """One lock per database file so two sessions never seed the same file at once."""
    with _locks_guard:
        return _build_locks.setdefault(str(path), threading.Lock())


def seeded_on() -> str | None:
    """Date the current database was seeded (demo dates are relative to it)."""
    conn = connect()
    try:
        r = conn.execute("SELECT value FROM demo_state WHERE key='seeded_on'").fetchone()
        return r[0] if r else None
    except sqlite3.Error:
        return None
    finally:
        conn.close()


def connect(path: Path | str | None = None) -> sqlite3.Connection:
    conn = sqlite3.connect(str(path or db_path()), timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    return conn


@contextmanager
def tx(path: Path | str | None = None):
    """Short write transaction: commit on success, roll back on error, always close."""
    conn = connect(path)
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db(path: Path | str | None = None, fresh: bool = False) -> None:
    p = Path(path or db_path())
    p.parent.mkdir(parents=True, exist_ok=True)
    if fresh:
        for suffix in ("", "-wal", "-shm"):
            f = Path(str(p) + suffix)
            if f.exists():
                f.unlink()
    with tx(p) as conn:
        conn.executescript(SCHEMA_PATH.read_text())


def _rows(cur) -> list[dict]:
    return [dict(r) for r in cur.fetchall()]


def _one(cur) -> dict | None:
    r = cur.fetchone()
    return dict(r) if r else None


# ---------------------------------------------------------------------------
# Demo state
# ---------------------------------------------------------------------------

def get_stage() -> str:
    conn = connect()
    try:
        r = conn.execute("SELECT value FROM demo_state WHERE key='stage'").fetchone()
        return r["value"] if r else "A"
    finally:
        conn.close()


def get_live_comp_id() -> int | None:
    conn = connect()
    try:
        r = conn.execute("SELECT value FROM demo_state WHERE key='live_comp_id'").fetchone()
        return int(r["value"]) if r and r["value"] else None
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Competitions (directory)
# ---------------------------------------------------------------------------

def comp_status(comp: dict, now: datetime) -> str:
    """upcoming / live / past, derived from the (simulated) clock, never stored by hand."""
    if comp.get("status") == "draft":
        return "draft"
    d = now.date().isoformat()
    if d < comp["start_date"]:
        return "upcoming"
    if d <= comp["end_date"]:
        return "live"
    return "past"


def registration_state(comp: dict, now: datetime) -> str:
    """not_open / open / closed for registration."""
    opens = clock.parse(comp.get("registration_open"))
    closes = clock.parse(comp.get("registration_close"))
    if opens and now < opens:
        return "not_open"
    if closes and now > closes:
        return "closed"
    return "open"


def comp_badge(comp: dict, now: datetime) -> str:
    """Status badge text for cards: Registration Open, Opens Dec 1, Live, Results, ..."""
    status = comp_status(comp, now)
    if status == "live":
        return "Live"
    if status == "past":
        return "Results Posted"
    reg = registration_state(comp, now)
    if reg == "open":
        return "Registration Open"
    if reg == "not_open":
        opens = clock.parse(comp["registration_open"])
        return f"Opens {opens.strftime('%b')} {opens.day}"
    return "Registration Closed"


def _decorate(conn, comps: list[dict], now: datetime) -> list[dict]:
    for c in comps:
        c["status"] = comp_status(c, now)
        c["badge"] = comp_badge(c, now)
        c["registration_state"] = registration_state(c, now)
        c["styles"] = [
            r["name"]
            for r in conn.execute(
                "SELECT s.name FROM comp_styles cs JOIN styles s USING(style_id) "
                "WHERE cs.comp_id=? ORDER BY s.sort_order",
                (c["comp_id"],),
            )
        ]
        c["levels"] = [
            r["name"]
            for r in conn.execute(
                "SELECT DISTINCT l.name, l.level_rank FROM comp_levels cl JOIN levels l USING(level_id) "
                "WHERE cl.comp_id=? ORDER BY l.level_rank",
                (c["comp_id"],),
            )
        ]
    return comps


_COMP_SELECT = (
    "SELECT c.*, s.name AS host_school, s.abbreviation AS host_abbr "
    "FROM competitions c LEFT JOIN schools s ON s.school_id = c.host_school_id "
)


def list_comps(status: str | None = None, query: str | None = None, filters: dict | None = None,
               profile_id: int | None = None) -> list[dict]:
    """Directory listing.

    status: upcoming / live / past / None (all). query matches name, host school, city, state.
    filters: {"state": "TX", "style": "Latin", "level": "Silver", "date": "30d"|"season"|None,
              "saved_only": bool}
    profile_id: when given, each comp gets a `saved` flag.
    """
    filters = filters or {}
    conn = connect()
    try:
        now = clock.get_now(conn)
        comps = _rows(conn.execute(_COMP_SELECT + "WHERE c.published=1 ORDER BY c.start_date"))
        comps = _decorate(conn, comps, now)
        saved = set()
        if profile_id:
            saved = {r["comp_id"] for r in conn.execute(
                "SELECT comp_id FROM saved_comps WHERE profile_id=?", (profile_id,))}
    finally:
        conn.close()

    out = []
    q = (query or "").strip().lower()
    for c in comps:
        c["saved"] = c["comp_id"] in saved
        if status and c["status"] != status:
            continue
        if q:
            hay = " ".join(str(c.get(k) or "") for k in ("name", "host_school", "host_abbr", "city", "state", "venue")).lower()
            if q not in hay:
                continue
        if filters.get("state") and c["state"] != filters["state"]:
            continue
        if filters.get("style") and filters["style"] not in c["styles"]:
            continue
        if filters.get("level") and filters["level"] not in c["levels"]:
            continue
        if filters.get("date"):
            days = (datetime.strptime(c["start_date"], "%Y-%m-%d").date() - now.date()).days
            if filters["date"] == "30d" and not (0 <= days <= 30):
                continue
            if filters["date"] == "90d" and not (0 <= days <= 90):
                continue
            if filters["date"] == "season":
                s, e, _ = clock.season_of(now.date())
                if not (s.isoformat() <= c["start_date"] <= e.isoformat()):
                    continue
        if filters.get("saved_only") and not c["saved"]:
            continue
        out.append(c)
    # Past comps read best newest-first.
    if status == "past":
        out.sort(key=lambda c: c["start_date"], reverse=True)
    return out


def get_comp(comp_id: int) -> dict | None:
    conn = connect()
    try:
        now = clock.get_now(conn)
        c = _one(conn.execute(_COMP_SELECT + "WHERE c.comp_id=?", (comp_id,)))
        if not c:
            return None
        c = _decorate(conn, [c], now)[0]
        c["info_sections"] = _rows(conn.execute(
            "SELECT * FROM comp_info_sections WHERE comp_id=? ORDER BY sort_order", (comp_id,)))
        c["rings"] = _rows(conn.execute("SELECT * FROM rings WHERE comp_id=? ORDER BY ring_id", (comp_id,)))
        return c
    finally:
        conn.close()


def event_exists(event_id: int) -> bool:
    conn = connect()
    try:
        return conn.execute("SELECT 1 FROM events WHERE event_id=?", (event_id,)).fetchone() is not None
    finally:
        conn.close()


def comp_filter_options() -> dict:
    """Values for the directory filter chips, from data (not hard-coded)."""
    conn = connect()
    try:
        states = [r[0] for r in conn.execute(
            "SELECT DISTINCT state FROM competitions WHERE published=1 ORDER BY state")]
        styles = [r[0] for r in conn.execute("SELECT name FROM styles ORDER BY sort_order")]
        levels = [r[0] for r in conn.execute("SELECT name FROM levels ORDER BY level_rank")]
        return {"state": states, "style": styles, "level": levels}
    finally:
        conn.close()


def toggle_save_comp(profile_id: int, comp_id: int) -> bool:
    """Heart icon. Returns the new saved state."""
    with tx() as conn:
        exists = conn.execute(
            "SELECT 1 FROM saved_comps WHERE profile_id=? AND comp_id=?", (profile_id, comp_id)).fetchone()
        if exists:
            conn.execute("DELETE FROM saved_comps WHERE profile_id=? AND comp_id=?", (profile_id, comp_id))
            return False
        conn.execute("INSERT INTO saved_comps VALUES (?,?,?)",
                     (profile_id, comp_id, clock.to_iso(clock.get_now(conn))))
        return True


def next_comp_for(profile_id: int) -> dict | None:
    """Home hero: the dancer's next registered upcoming/live comp, else the next comp with
    registration open. Adds `hero_label` (NEXT COMPETITION / LIVE NOW / REGISTRATION OPEN)."""
    conn = connect()
    try:
        registered = {r[0] for r in conn.execute(
            "SELECT comp_id FROM registrations WHERE profile_id=?", (profile_id,))}
    finally:
        conn.close()
    active = [c for c in list_comps(profile_id=profile_id) if c["status"] in ("upcoming", "live")]
    mine = [c for c in active if c["comp_id"] in registered]
    if mine:
        c = mine[0]
        c["hero_label"] = "LIVE NOW" if c["status"] == "live" else "NEXT COMPETITION"
        c["registered"] = True
        return c
    open_ = [c for c in active if c["registration_state"] == "open" or c["status"] == "live"]
    if open_:
        c = open_[0]
        c["hero_label"] = "LIVE NOW" if c["status"] == "live" else "REGISTRATION OPEN"
        c["registered"] = False
        return c
    return None


# ---------------------------------------------------------------------------
# Profiles
# ---------------------------------------------------------------------------

_DANCER_SELECT = (
    "SELECT d.*, s.name AS school, s.abbreviation AS school_abbr "
    "FROM dancer_profiles d LEFT JOIN schools s USING(school_id) "
)


def list_dancers(include_organizers: bool = False) -> list[dict]:
    where = "" if include_organizers else "WHERE d.is_organizer=0 "
    conn = connect()
    try:
        return _rows(conn.execute(_DANCER_SELECT + where + "ORDER BY d.profile_id"))
    finally:
        conn.close()


def get_dancer(profile_id: int) -> dict | None:
    conn = connect()
    try:
        return _one(conn.execute(_DANCER_SELECT + "WHERE d.profile_id=?", (profile_id,)))
    finally:
        conn.close()


def get_organizer() -> dict | None:
    conn = connect()
    try:
        return _one(conn.execute(_DANCER_SELECT + "WHERE d.is_organizer=1 ORDER BY d.profile_id LIMIT 1"))
    finally:
        conn.close()


def find_partner(query: str, exclude_profile_id: int | None = None) -> list[dict]:
    """Partner lookup. An exact account code (e.g. MC-4821) wins; name search is a convenience."""
    q = (query or "").strip()
    if not q:
        return []
    conn = connect()
    try:
        exact = _rows(conn.execute(_DANCER_SELECT + "WHERE upper(d.account_code)=upper(?) AND d.is_organizer=0", (q,)))
        if exact:
            return [d for d in exact if d["profile_id"] != exclude_profile_id]
        like = f"%{q.lower()}%"
        rows = _rows(conn.execute(
            _DANCER_SELECT + "WHERE d.is_organizer=0 AND lower(d.first_name || ' ' || d.last_name) LIKE ? "
            "ORDER BY d.last_name LIMIT 10", (like,)))
        return [d for d in rows if d["profile_id"] != exclude_profile_id]
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Notifications (badge only in phase 1; inbox in phase 3)
# ---------------------------------------------------------------------------

def get_unread_count(profile_id: int) -> int:
    conn = connect()
    try:
        return conn.execute(
            "SELECT COUNT(*) FROM notifications WHERE profile_id=? AND read_at IS NULL", (profile_id,)
        ).fetchone()[0]
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Profile stats (thin wrapper; logic in core.profile_stats so Home and Profile share it)
# ---------------------------------------------------------------------------

from core import profile_stats as _ps  # noqa: E402


def get_profile_stats(profile_id: int, season: str | None = None) -> dict:
    from core import profile_stats

    conn = connect()
    try:
        return profile_stats.season_counters(conn, profile_id, season)
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Registration, sign-up, payment (logic in core.registration)
# ---------------------------------------------------------------------------
from core import registration as _reg  # noqa: E402

EntryError = _reg.EntryError
levels_text = _reg.levels_text
level_list = _reg.level_list


def register(profile_id, comp_id, role, age_division, levels) -> str:
    """Step 1: creates (or updates) a pending registration; returns the registration ID."""
    with tx() as conn:
        return _reg.register(conn, profile_id, comp_id, role, age_division, levels)


def get_registration(registration_id) -> dict | None:
    conn = connect()
    try:
        return _reg.get_registration(conn, registration_id)
    finally:
        conn.close()


def get_registration_for(profile_id, comp_id) -> dict | None:
    conn = connect()
    try:
        return _reg.registration_for(conn, profile_id, comp_id)
    finally:
        conn.close()


def list_events(comp_id, registration_id) -> list[dict]:
    conn = connect()
    try:
        return _reg.list_events(conn, comp_id, registration_id)
    finally:
        conn.close()


def add_entry(registration_id, event_id, mode, partner_reg_id=None, role=None) -> int:
    with tx() as conn:
        return _reg.add_entry(conn, registration_id, event_id, mode, partner_reg_id, role)


def set_dance(registration_id, couples_event_id, mode, partner_profile_id=None, role=None) -> None:
    """Sign-up row, couples part: partner / tba, or None to remove it."""
    with tx() as conn:
        _reg.set_dance(conn, registration_id, couples_event_id, mode, partner_profile_id, role)


def set_solo(registration_id, couples_event_id, solo_event_id, role=None) -> None:
    """Sign-up row, Solo Proficiency part: the solo event id, or None to remove it."""
    with tx() as conn:
        _reg.set_solo(conn, registration_id, couples_event_id, solo_event_id, role)


def comp_levels_for(comp_id, style) -> list[str]:
    """Levels the comp offers in one style (Register step 1 dropdowns)."""
    conn = connect()
    try:
        return [r[0] for r in conn.execute(
            "SELECT l.name FROM comp_levels cl JOIN levels l USING(level_id) JOIN styles s USING(style_id) "
            "WHERE cl.comp_id=? AND s.name=? ORDER BY l.level_rank", (comp_id, style))]
    finally:
        conn.close()


def entries_by_dance(registration_id) -> dict:
    conn = connect()
    try:
        return _reg.entries_by_dance(conn, registration_id)
    finally:
        conn.close()


def price_order(registration_id) -> dict:
    conn = connect()
    try:
        return _reg.price_order(conn, registration_id)
    finally:
        conn.close()


def pay(registration_id) -> dict:
    """Simulated TEST MODE payment of the amount due."""
    with tx() as conn:
        return _reg.pay(conn, registration_id)


def get_order(order_id) -> dict | None:
    conn = connect()
    try:
        return _reg.get_order(conn, order_id)
    finally:
        conn.close()


def list_comp_events(comp_id) -> list[dict]:
    """Comp Info > Events tab: couples events grouped by style and level."""
    conn = connect()
    try:
        return _rows(conn.execute(
            "SELECT s.name AS style, l.name AS level, l.level_rank, group_concat(d.name, ', ') AS dances, "
            "COUNT(*) AS n FROM (SELECT * FROM events WHERE comp_id=? AND is_solo_proficiency=0 ORDER BY dance_id) e "
            "JOIN styles s USING(style_id) JOIN levels l USING(level_id) JOIN dances d USING(dance_id) "
            "GROUP BY s.style_id, l.level_id ORDER BY s.sort_order, l.level_rank", (comp_id,)))
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# My Events, TBA matching, inbox (logic in core.matching / core.my_events)
# ---------------------------------------------------------------------------
from core import matching as _match  # noqa: E402
from core import my_events as _me  # noqa: E402
from core import notify as _notify  # noqa: E402


def _read(fn, *args):
    conn = connect()
    try:
        return fn(conn, *args)
    finally:
        conn.close()


def my_registrations(profile_id) -> list[dict]:
    return _read(_me.my_registrations, profile_id)


def get_entries(registration_id) -> list[dict]:
    return _read(_me.get_entries, registration_id)


def get_proposals(profile_id, comp_id=None) -> list[dict]:
    # expiry may write, so use a transaction
    with tx() as conn:
        return _me.get_proposals(conn, profile_id, comp_id)


def respond_to_proposal(proposal_id, profile_id, accept) -> dict:
    with tx() as conn:
        return _match.respond(conn, proposal_id, profile_id, accept)


def run_matching(comp_id, auto_accept_except=None) -> dict:
    """Demo Control: one matching pass. auto_accept_except = profile ids that answer themselves."""
    with tx() as conn:
        return _match.run_matching(conn, comp_id, auto_accept_except)


def get_tba_overview(registration_id) -> list[dict]:
    return _read(_me.tba_overview, registration_id)


def get_requests(profile_id) -> list[dict]:
    return _read(_me.requests, profile_id)


def get_notifications(profile_id, category=None) -> list[dict]:
    return _read(_me.get_notifications, profile_id, category)


def latest_notification_id(profile_id) -> int:
    conn = connect()
    try:
        return conn.execute("SELECT COALESCE(MAX(notification_id), 0) FROM notifications WHERE profile_id=?",
                            (profile_id,)).fetchone()[0]
    finally:
        conn.close()


def notifications_after(profile_id, notification_id) -> list[dict]:
    """New notifications since an id (for toasts)."""
    return [n for n in get_notifications(profile_id) if n["notification_id"] > notification_id]


def mark_read(notification_id) -> None:
    with tx() as conn:
        conn.execute("UPDATE notifications SET read_at=? WHERE notification_id=? AND read_at IS NULL",
                     (clock.to_iso(clock.get_now(conn)), notification_id))


def mark_all_read(profile_id) -> None:
    with tx() as conn:
        conn.execute("UPDATE notifications SET read_at=? WHERE profile_id=? AND read_at IS NULL",
                     (clock.to_iso(clock.get_now(conn)), profile_id))


def get_notification_prefs(profile_id) -> dict:
    conn = connect()
    try:
        return {t: _notify.enabled(conn, profile_id, t) for t in _notify.TYPES}
    finally:
        conn.close()


def set_notification_pref(profile_id, ntype, enabled) -> None:
    with tx() as conn:
        conn.execute("INSERT INTO notification_prefs(profile_id, type, enabled) VALUES (?,?,?) "
                     "ON CONFLICT(profile_id, type) DO UPDATE SET enabled=excluded.enabled",
                     (profile_id, ntype, int(bool(enabled))))


def time_ago(ts) -> str:
    conn = connect()
    try:
        return _me.time_ago(ts, clock.get_now(conn))
    finally:
        conn.close()


def reset_demo() -> None:
    """Demo Control: rebuild the seeded scenario (stage A, real clock, no schedule published)."""
    from seed import generate_data
    generate_data.build()


# ---------------------------------------------------------------------------
# Live comp day: schedule, delay, Demo Control (logic in core.schedule / core.delay / core.demo)
# ---------------------------------------------------------------------------
from core import delay as _delay  # noqa: E402
from core import demo as _demo  # noqa: E402


def start_next_heat(comp_id, ring_id=None) -> dict:
    with tx() as conn:
        return _demo.start_next_heat(conn, comp_id, ring_id)


def add_delay(comp_id, ring_id=None, minutes=12) -> dict:
    with tx() as conn:
        return _demo.add_delay(conn, comp_id, minutes, ring_id)


def simulate_results_late(comp_id, ring_id=None, minutes=8) -> dict:
    with tx() as conn:
        return _demo.simulate_results_late(conn, comp_id, minutes, ring_id)


def send_announcement(comp_id, text) -> int:
    with tx() as conn:
        return _demo.send_announcement(conn, comp_id, text)


def live_summary(comp_id) -> list[dict]:
    return _read(_demo.live_summary, comp_id)


def get_schedule(registration_id=None, comp_id=None) -> dict:
    """Schedule screen data.

    Returns {"published", "rings": [{ring, tier, offset, reason, current}], "items": [...],
             "mine": [...], "next": {...} | None}. Items carry scheduled time, ETA, confidence,
    heat number, status and whether the heat is mine (first rounds; later rounds only if recalled)."""
    conn = connect()
    try:
        if registration_id and not comp_id:
            comp_id = conn.execute("SELECT comp_id FROM registrations WHERE registration_id=?",
                                   (registration_id,)).fetchone()[0]
        published = conn.execute("SELECT 1 FROM heats h JOIN rings r USING(ring_id) WHERE r.comp_id=? LIMIT 1",
                                 (comp_id,)).fetchone() is not None
        out = {"published": published, "rings": _demo.live_summary(conn, comp_id), "items": [], "next": None}
        if not published:
            return out
        cache: dict = {}
        mine_events, mine_detail = {}, {}
        if registration_id:
            for e in conn.execute(
                    "SELECT * FROM entries WHERE status != 'scratched' AND ? IN (lead_registration_id, follow_registration_id)",
                    (registration_id,)).fetchall():
                mode = _reg.entry_mode(conn, e)
                if mode == "partner":
                    other = e["follow_registration_id"] if e["lead_registration_id"] == registration_id else e["lead_registration_id"]
                    p = _reg.get_registration(conn, other)
                    mine_detail[e["event_id"]] = f"With {_reg.short_name(p['first_name'], p['last_name'])}"
                elif mode == "tba":
                    mine_detail[e["event_id"]] = "Pending partner"
                else:
                    mine_detail[e["event_id"]] = "Solo Proficiency"
                mine_events[e["event_id"]] = mode
        now = clock.get_now(conn)
        rings = {r["ring_id"]: r["ring"] for r in out["rings"]}
        for h in conn.execute(
                "SELECT h.heat_id, h.heat_number, h.ring_id, h.duration_min, h.status, ro.name AS round_name, ro.sequence, "
                "ro.event_id, l.name AS level, s.name AS style, d.name AS dance, e.is_solo_proficiency "
                "FROM heats h JOIN rounds ro USING(round_id) JOIN events e USING(event_id) JOIN levels l USING(level_id) "
                "JOIN styles s USING(style_id) JOIN dances d USING(dance_id) JOIN rings r ON r.ring_id = h.ring_id "
                "WHERE r.comp_id=? ORDER BY h.scheduled_start, h.heat_number", (comp_id,)).fetchall():
            eta = _delay.eta_for(conn, h["heat_id"], cache)
            presumed_done = eta["tier"] == "scheduled" and eta["scheduled"] + timedelta(minutes=h["duration_min"]) <= now
            item = {**dict(h), "kind": "heat", "ring": rings[h["ring_id"]], "scheduled": eta["scheduled"],
                    "eta": eta["eta"], "tier": eta["tier"], "offset": eta["offset"], "heats_away": eta["heats_away"],
                    "label": f"{h['level']} {h['style']} · {h['dance']}" + (" (Solo)" if h["is_solo_proficiency"] else ""),
                    "mine": h["event_id"] in mine_events and (h["sequence"] == 1 or mine_events[h["event_id"]] != "tba"),
                    "later_round": h["sequence"] > 1, "detail": mine_detail.get(h["event_id"]),
                    "pending_partner": mine_events.get(h["event_id"]) == "tba",
                    "presumed_done": presumed_done}
            out["items"].append(item)
        for b in conn.execute("SELECT si.*, r.name AS ring FROM schedule_items si JOIN rings r USING(ring_id) "
                              "WHERE si.comp_id=? AND si.type='break'", (comp_id,)).fetchall():
            start = clock.parse(b["start"])
            out["items"].append({"kind": "break", "ring_id": b["ring_id"], "ring": b["ring"], "label": b["label"],
                                 "scheduled": start, "eta": start, "duration_min": b["duration_min"],
                                 "status": "ended" if start + timedelta(minutes=b["duration_min"]) <= now else "scheduled"})
        out["items"].sort(key=lambda x: (x["scheduled"], x.get("heat_number", 0)))
        if registration_id:
            nxt = _delay.next_heat_for(conn, registration_id, cache)
            if nxt:
                out["next"] = next(i for i in out["items"] if i.get("heat_id") == nxt["heat_id"])
        out["now"] = now
        return out
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Results and profile (logic in core.results / core.profile_stats / core.claims / core.demo)
# ---------------------------------------------------------------------------
from core import claims as _claims  # noqa: E402
from core import results as _results  # noqa: E402

ClaimError = _claims.ClaimError


def post_callbacks(comp_id) -> dict:
    with tx() as conn:
        return _demo.post_callbacks(conn, comp_id)


def post_finals(comp_id) -> dict:
    with tx() as conn:
        return _demo.post_finals(conn, comp_id)


def list_results(profile_id, comp_id) -> list[dict]:
    """Screen 08 My Results: one card per entry with the latest posted outcome."""
    return _read(_results.my_results, profile_id, comp_id)


def list_all_results(comp_id, style=None, level=None) -> list[dict]:
    return _read(_results.all_results, comp_id, style, level)


def get_round_results(profile_id, event_id) -> dict:
    """Screen 09: rounds with per-judge recall marks, BCE callback matrices, final scoresheet."""
    return _read(_results.round_detail, event_id, profile_id)


def results_comps(profile_id) -> list[dict]:
    """Comps with posted results that this dancer entered, plus the live comp, newest first."""
    conn = connect()
    try:
        rows = _ps.recent_comps(conn, profile_id)
        live = get_live_comp_id()
        if live and not any(r["comp_id"] == live for r in rows):
            c = conn.execute("SELECT comp_id, name, start_date, end_date FROM competitions WHERE comp_id=?", (live,)).fetchone()
            rows.insert(0, {**dict(c), "events": 0})
        return rows
    finally:
        conn.close()


def get_seasons(profile_id) -> list[str]:
    return _read(_ps.seasons, profile_id)


ALL_SEASONS = _ps.ALL_SEASONS


def get_level_history(profile_id) -> list[dict]:
    return _read(_ps.level_history, profile_id)


def get_levels_by_season(profile_id) -> dict:
    return _read(_ps.levels_by_season, profile_id)


def get_progression_points(profile_id, style) -> list[dict]:
    return _read(_ps.progression_points, profile_id, style)


def get_season_results(profile_id, season=None) -> list[dict]:
    return _read(_ps.season_results, profile_id, season)


def get_chart_filters(profile_id, season=None) -> list[tuple]:
    return _read(_ps.filter_options, profile_id, season)


def get_chart_points(profile_id, style, level, dance, season=None) -> list[dict]:
    return _read(_ps.chart_points, profile_id, style, level, dance, season)


def get_placement_table(profile_id, style, level, dance, season=None) -> dict:
    return _read(_ps.placement_table, profile_id, style, level, dance, season)


def list_recent_comps(profile_id, season=None) -> list[dict]:
    return _read(_ps.recent_comps, profile_id, season)


def lookup_claim(registration_id) -> dict:
    return _read(_claims.lookup, registration_id)


def claim_code_for_demo(registration_id) -> str:
    """TEST MODE only: the simulated code a real build would email."""
    return _claims.claim_code((registration_id or "").strip().upper())


def claim_registration(profile_id, registration_id, code) -> dict:
    with tx() as conn:
        return _claims.claim(conn, profile_id, registration_id, code)


# ---------------------------------------------------------------------------
# Organizer Setup Wizard (logic in core.wizard)
# ---------------------------------------------------------------------------
from core import wizard as _wiz  # noqa: E402

WizardError = _wiz.WizardError


def create_comp(basics) -> int:
    with tx() as conn:
        return _wiz.create_comp(conn, basics)


def save_style_level_matrix(comp_id, matrix, solo=True) -> dict:
    with tx() as conn:
        return _wiz.save_style_level_matrix(conn, comp_id, matrix, solo)


def save_schedule(comp_id, plan) -> dict:
    with tx() as conn:
        return _wiz.save_schedule(conn, comp_id, plan)


def save_judges_rules(comp_id, judges, sections) -> dict:
    with tx() as conn:
        return _wiz.save_judges_rules(conn, comp_id, judges, sections)


def publish_comp(comp_id) -> dict:
    with tx() as conn:
        return _wiz.publish_comp(conn, comp_id)


def wizard_reference() -> dict:
    return _read(_wiz.reference)


def wizard_template(name) -> dict:
    return _read(_wiz.template, name)


def wizard_default_dances(style, level) -> list[str]:
    return _read(_wiz.default_dances, style, level)


def wizard_matrix(comp_id) -> dict:
    return _read(_wiz.matrix_of, comp_id)


def wizard_plan(comp_id) -> dict:
    return _read(_wiz.get_plan, comp_id)


def wizard_suggest_rings(comp_id) -> dict:
    return _read(_wiz.suggest_style_rings, comp_id)


def wizard_draft_schedule(comp_id, plan) -> list[dict]:
    return _read(_wiz.draft_schedule, comp_id, plan)


def wizard_checklist(comp_id) -> list[tuple]:
    return _read(_wiz.checklist, comp_id)


def wizard_drafts() -> list[dict]:
    return _read(_wiz.drafts)


def wizard_basics(comp_id) -> dict:
    return _read(_wiz.basics_of, comp_id)


def list_schools() -> list[dict]:
    conn = connect()
    try:
        return _rows(conn.execute("SELECT * FROM schools ORDER BY name"))
    finally:
        conn.close()


def all_comps_for_copy() -> list[dict]:
    conn = connect()
    try:
        return _rows(conn.execute("SELECT comp_id, name, start_date FROM competitions WHERE published=1 ORDER BY start_date DESC"))
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Accounts (logic in core.accounts)
# ---------------------------------------------------------------------------
from core import accounts as _acct  # noqa: E402

AccountError = _acct.AccountError


def create_account(first, last, email, role, levels=None, city="", state="") -> dict:
    with tx() as conn:
        return _acct.create_account(conn, first, last, email, role, levels, city, state)


def dumps(obj) -> str:
    return json.dumps(obj, separators=(",", ":"))
