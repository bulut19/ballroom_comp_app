"""Create a dancer account (SPEC 3.1). School is verified by the school email domain; no phone or
full birthdate is collected. Each account gets a short public account code for partner lookup."""
from __future__ import annotations

import json
import random
import re
import sqlite3


class AccountError(ValueError):
    pass


EMAIL = re.compile(r"^[^@\s]+@([^@\s]+\.[^@\s]+)$")


def school_for_email(conn, email: str) -> dict | None:
    m = EMAIL.match((email or "").strip().lower())
    if not m:
        return None
    r = conn.execute("SELECT * FROM schools WHERE lower(email_domain)=?", (m.group(1),)).fetchone()
    return dict(r) if r else None


def create_account(conn: sqlite3.Connection, first: str, last: str, email: str, role: str,
                   levels: dict | None = None, city: str = "", state: str = "") -> dict:
    first, last, email = (first or "").strip(), (last or "").strip(), (email or "").strip().lower()
    if not first or not last:
        raise AccountError("First and last name are required.")
    if role not in ("lead", "follow", "both"):
        raise AccountError("Pick a role preference.")
    if not EMAIL.match(email):
        raise AccountError("Enter a valid email address.")
    school = school_for_email(conn, email)
    if not school:
        raise AccountError("Use your school email. Its domain verifies your school (demo domains end in .example).")
    if conn.execute("SELECT 1 FROM dancer_profiles WHERE lower(email)=?", (email,)).fetchone():
        raise AccountError("An account with that email already exists.")
    rnd = random.Random(email)
    initials = (first[0] + last[0]).upper()
    while True:
        code = f"{initials}-{rnd.randint(1000, 9999)}"
        if not conn.execute("SELECT 1 FROM dancer_profiles WHERE account_code=?", (code,)).fetchone():
            break
    pid = conn.execute(
        "INSERT INTO dancer_profiles(account_code, first_name, last_name, email, school_id, role_pref, city, state, "
        "default_levels_json, source_id) VALUES (?,?,?,?,?,?,?,?,?,?)",
        (code, first, last, email, school["school_id"], role, city.strip() or school["city"],
         (state.strip() or school["state"]).upper(), json.dumps({k: v for k, v in (levels or {}).items() if v}), code)).lastrowid
    return {"profile_id": pid, "account_code": code, "school": school["name"]}
