-- Canonical SQLite schema (docs/SPEC.md section 5, v1.4).
-- Source-backed tables carry source_system (mock, bce, o2cm), source_id, last_synced_at.
-- Dates are ISO strings: DATE as 'YYYY-MM-DD', timestamps as 'YYYY-MM-DDTHH:MM:SS'.

PRAGMA foreign_keys = ON;

-- ---------- Reference data ----------
CREATE TABLE IF NOT EXISTS schools (
    school_id      INTEGER PRIMARY KEY,
    name           TEXT NOT NULL UNIQUE,
    abbreviation   TEXT NOT NULL,
    email_domain   TEXT NOT NULL,
    city           TEXT,
    state          TEXT,
    source_system  TEXT NOT NULL DEFAULT 'mock',
    source_id      TEXT,
    last_synced_at TEXT
);

CREATE TABLE IF NOT EXISTS styles (
    style_id   INTEGER PRIMARY KEY,
    name       TEXT NOT NULL UNIQUE,      -- Latin, Smooth, Rhythm, Standard, Country Western, Night Club
    family     TEXT NOT NULL,             -- international / american / social
    sort_order INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS dances (
    dance_id   INTEGER PRIMARY KEY,
    style_id   INTEGER NOT NULL REFERENCES styles(style_id),
    name       TEXT NOT NULL,
    sort_order INTEGER NOT NULL,
    UNIQUE (style_id, name)
);

CREATE TABLE IF NOT EXISTS levels (
    level_id   INTEGER PRIMARY KEY,
    name       TEXT NOT NULL UNIQUE,      -- normalized level name
    level_rank INTEGER NOT NULL           -- 1 = lowest
);

-- Which levels exist for which style (reference, before per-comp config).
CREATE TABLE IF NOT EXISTS style_levels (
    style_id INTEGER NOT NULL REFERENCES styles(style_id),
    level_id INTEGER NOT NULL REFERENCES levels(level_id),
    PRIMARY KEY (style_id, level_id)
);

-- Raw platform level names mapped to a normalized rank.
CREATE TABLE IF NOT EXISTS level_map (
    platform       TEXT NOT NULL,         -- bce, o2cm, mock
    style_family   TEXT NOT NULL,         -- international / american / social / any
    level_name_raw TEXT NOT NULL,
    level_rank     INTEGER NOT NULL,
    PRIMARY KEY (platform, style_family, level_name_raw)
);

-- ---------- People ----------
CREATE TABLE IF NOT EXISTS dancer_profiles (
    profile_id     INTEGER PRIMARY KEY,
    account_code   TEXT NOT NULL UNIQUE,  -- short public code, e.g. MC-4821
    first_name     TEXT NOT NULL,
    last_name      TEXT NOT NULL,
    email          TEXT NOT NULL UNIQUE,
    school_id      INTEGER REFERENCES schools(school_id),
    role_pref      TEXT NOT NULL CHECK (role_pref IN ('lead', 'follow', 'both')),
    city           TEXT,
    state          TEXT,
    is_organizer   INTEGER NOT NULL DEFAULT 0,
    default_levels_json TEXT NOT NULL DEFAULT '{}',  -- prefill for Register step 1, {"Latin": "Silver"}
    source_system  TEXT NOT NULL DEFAULT 'mock',
    source_id      TEXT,
    last_synced_at TEXT
);

-- ---------- Competitions ----------
CREATE TABLE IF NOT EXISTS competitions (
    comp_id            INTEGER PRIMARY KEY,
    name               TEXT NOT NULL,
    host_school_id     INTEGER REFERENCES schools(school_id),
    venue              TEXT,
    city               TEXT,
    state              TEXT,
    start_date         TEXT NOT NULL,
    end_date           TEXT NOT NULL,
    registration_open  TEXT,               -- timestamp
    registration_close TEXT,               -- timestamp
    tba_deadline       TEXT,               -- timestamp
    status             TEXT NOT NULL DEFAULT 'upcoming'
                       CHECK (status IN ('draft', 'upcoming', 'live', 'past')),
    hero_image         TEXT,               -- one of dancefloor.jpg, dancers.jpg, stage.jpg, tower.jpg
    platform           TEXT,               -- bce / o2cm
    website_url        TEXT,
    comp_type          TEXT NOT NULL DEFAULT 'Collegiate',
    about              TEXT,
    registration_fee   REAL NOT NULL DEFAULT 0,
    event_fee          REAL NOT NULL DEFAULT 0,
    late_fee           REAL NOT NULL DEFAULT 0,
    published          INTEGER NOT NULL DEFAULT 1,
    source_system      TEXT NOT NULL DEFAULT 'mock',
    source_id          TEXT,
    last_synced_at     TEXT
);

CREATE TABLE IF NOT EXISTS saved_comps (
    profile_id INTEGER NOT NULL REFERENCES dancer_profiles(profile_id),
    comp_id    INTEGER NOT NULL REFERENCES competitions(comp_id),
    saved_at   TEXT NOT NULL,
    PRIMARY KEY (profile_id, comp_id)
);

CREATE TABLE IF NOT EXISTS comp_info_sections (
    section_id   INTEGER PRIMARY KEY,
    comp_id      INTEGER NOT NULL REFERENCES competitions(comp_id),
    section_type TEXT NOT NULL CHECK (section_type IN ('venue', 'rules', 'dress_code', 'special', 'faq')),
    title        TEXT NOT NULL,
    body         TEXT NOT NULL,
    sort_order   INTEGER NOT NULL DEFAULT 0
);

-- Per-comp configuration from the organizer wizard.
CREATE TABLE IF NOT EXISTS comp_styles (
    comp_id  INTEGER NOT NULL REFERENCES competitions(comp_id),
    style_id INTEGER NOT NULL REFERENCES styles(style_id),
    PRIMARY KEY (comp_id, style_id)
);

CREATE TABLE IF NOT EXISTS comp_levels (
    comp_id  INTEGER NOT NULL REFERENCES competitions(comp_id),
    style_id INTEGER NOT NULL REFERENCES styles(style_id),
    level_id INTEGER NOT NULL REFERENCES levels(level_id),
    PRIMARY KEY (comp_id, style_id, level_id)
);

CREATE TABLE IF NOT EXISTS comp_dances (
    comp_id  INTEGER NOT NULL REFERENCES competitions(comp_id),
    style_id INTEGER NOT NULL REFERENCES styles(style_id),
    level_id INTEGER NOT NULL REFERENCES levels(level_id),
    dance_id INTEGER NOT NULL REFERENCES dances(dance_id),
    PRIMARY KEY (comp_id, level_id, dance_id)
);

CREATE TABLE IF NOT EXISTS rings (
    ring_id INTEGER PRIMARY KEY,
    comp_id INTEGER NOT NULL REFERENCES competitions(comp_id),
    name    TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS events (
    event_id            INTEGER PRIMARY KEY,
    comp_id             INTEGER NOT NULL REFERENCES competitions(comp_id),
    style_id            INTEGER NOT NULL REFERENCES styles(style_id),
    level_id            INTEGER NOT NULL REFERENCES levels(level_id),
    dance_id            INTEGER NOT NULL REFERENCES dances(dance_id),
    name                TEXT NOT NULL,
    role_restriction    TEXT NOT NULL DEFAULT 'none' CHECK (role_restriction IN ('leader', 'follower', 'none')),
    is_solo_proficiency INTEGER NOT NULL DEFAULT 0,
    fee                 REAL NOT NULL DEFAULT 0,
    round_structure     TEXT,               -- e.g. 'Q,S,F'
    source_system       TEXT NOT NULL DEFAULT 'mock',
    source_id           TEXT,
    last_synced_at      TEXT
);
CREATE INDEX IF NOT EXISTS idx_events_comp ON events(comp_id);

-- ---------- Registration and payment ----------
CREATE TABLE IF NOT EXISTS orders (
    order_id   INTEGER PRIMARY KEY,
    order_no   TEXT NOT NULL UNIQUE,
    registration_id TEXT,                     -- each dancer pays for their own registration
    date       TEXT NOT NULL,
    amount     REAL NOT NULL,
    status     TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'paid', 'refunded')),
    receipt_no TEXT,
    test_mode  INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS payments (
    payment_id INTEGER PRIMARY KEY,
    order_id   INTEGER NOT NULL REFERENCES orders(order_id),
    amount     REAL NOT NULL,
    method     TEXT NOT NULL DEFAULT 'test_card',
    paid_at    TEXT NOT NULL,
    test_mode  INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS registrations (
    registration_id TEXT PRIMARY KEY,       -- unique per comp, e.g. LSC-0142
    comp_id         INTEGER NOT NULL REFERENCES competitions(comp_id),
    profile_id      INTEGER REFERENCES dancer_profiles(profile_id),  -- null until claimed (history)
    registered_by   INTEGER REFERENCES dancer_profiles(profile_id),
    role            TEXT NOT NULL CHECK (role IN ('lead', 'follow', 'both')),
    status          TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'paid')),
    levels_json     TEXT NOT NULL DEFAULT '{}',   -- {"Latin": "Silver", ...}
    age_division    TEXT NOT NULL DEFAULT 'Collegiate',
    school_id       INTEGER REFERENCES schools(school_id),
    back_number     INTEGER,                  -- competitor number, used as couple number for the lead
    dancer_name_raw TEXT,                     -- name as printed by the source; display only, never used to link
    order_id        INTEGER REFERENCES orders(order_id),
    created_at      TEXT NOT NULL,
    source_system   TEXT NOT NULL DEFAULT 'mock',
    source_id       TEXT,
    last_synced_at  TEXT
);
CREATE INDEX IF NOT EXISTS idx_reg_profile ON registrations(profile_id);
CREATE INDEX IF NOT EXISTS idx_reg_comp ON registrations(comp_id);

CREATE TABLE IF NOT EXISTS registration_claims (
    claim_id        INTEGER PRIMARY KEY,
    profile_id      INTEGER NOT NULL REFERENCES dancer_profiles(profile_id),
    registration_id TEXT NOT NULL REFERENCES registrations(registration_id),
    method          TEXT NOT NULL,          -- email_match / code / organizer
    verified_at     TEXT
);

-- ---------- Entries and TBA ----------
CREATE TABLE IF NOT EXISTS entries (
    entry_id               INTEGER PRIMARY KEY,
    event_id               INTEGER NOT NULL REFERENCES events(event_id),
    lead_registration_id   TEXT REFERENCES registrations(registration_id),
    follow_registration_id TEXT REFERENCES registrations(registration_id),  -- null for solo
    couple_number          INTEGER,
    status                 TEXT NOT NULL DEFAULT 'confirmed'
                           CHECK (status IN ('confirmed', 'pending_partner', 'tba', 'scratched')),
    created_at             TEXT NOT NULL,
    source_system          TEXT NOT NULL DEFAULT 'mock',
    source_id              TEXT,
    last_synced_at         TEXT
);
CREATE INDEX IF NOT EXISTS idx_entries_event ON entries(event_id);
CREATE INDEX IF NOT EXISTS idx_entries_lead ON entries(lead_registration_id);
CREATE INDEX IF NOT EXISTS idx_entries_follow ON entries(follow_registration_id);

CREATE TABLE IF NOT EXISTS tba_pool (
    pool_id      INTEGER PRIMARY KEY,
    entry_id     INTEGER NOT NULL REFERENCES entries(entry_id),
    event_id     INTEGER NOT NULL REFERENCES events(event_id),
    role         TEXT NOT NULL CHECK (role IN ('lead', 'follow')),
    requested_at TEXT NOT NULL,
    status       TEXT NOT NULL DEFAULT 'waiting'
                 CHECK (status IN ('waiting', 'proposed', 'matched', 'waitlisted', 'unmatched', 'withdrawn'))
);

CREATE TABLE IF NOT EXISTS tba_proposals (
    proposal_id INTEGER PRIMARY KEY,
    event_id    INTEGER NOT NULL REFERENCES events(event_id),
    entry_a     INTEGER NOT NULL REFERENCES entries(entry_id),
    entry_b     INTEGER NOT NULL REFERENCES entries(entry_id),
    proposed_at TEXT NOT NULL,
    expires_at  TEXT NOT NULL,
    accepted_a  INTEGER,                    -- null = no response, 1 = accepted, 0 = declined
    accepted_b  INTEGER,
    status      TEXT NOT NULL DEFAULT 'pending'
                CHECK (status IN ('pending', 'accepted', 'declined', 'expired'))
);

-- ---------- Schedule ----------
CREATE TABLE IF NOT EXISTS rounds (
    round_id       INTEGER PRIMARY KEY,
    event_id       INTEGER NOT NULL REFERENCES events(event_id),
    name           TEXT NOT NULL,           -- Quarterfinal / Semifinal / Final / ...
    sequence       INTEGER NOT NULL,
    source_system  TEXT NOT NULL DEFAULT 'mock',
    source_id      TEXT,
    last_synced_at TEXT
);

CREATE TABLE IF NOT EXISTS heats (
    heat_id         INTEGER PRIMARY KEY,
    round_id        INTEGER NOT NULL REFERENCES rounds(round_id),
    ring_id         INTEGER NOT NULL REFERENCES rings(ring_id),
    heat_number     INTEGER NOT NULL,
    scheduled_start TEXT NOT NULL,
    duration_min    REAL NOT NULL DEFAULT 2,
    status          TEXT NOT NULL DEFAULT 'scheduled'
                    CHECK (status IN ('scheduled', 'called', 'started', 'ended')),
    source_system   TEXT NOT NULL DEFAULT 'mock',
    source_id       TEXT,
    last_synced_at  TEXT
);

CREATE TABLE IF NOT EXISTS schedule_items (
    item_id      INTEGER PRIMARY KEY,
    comp_id      INTEGER NOT NULL REFERENCES competitions(comp_id),
    ring_id      INTEGER REFERENCES rings(ring_id),
    type         TEXT NOT NULL CHECK (type IN ('heat', 'break', 'awards')),
    heat_id      INTEGER REFERENCES heats(heat_id),
    label        TEXT,
    start        TEXT NOT NULL,
    duration_min REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS heat_status_log (
    log_id  INTEGER PRIMARY KEY,
    heat_id INTEGER REFERENCES heats(heat_id),
    ring_id INTEGER REFERENCES rings(ring_id),
    status  TEXT NOT NULL,                  -- called / started / ended / delay / results_late
    ts      TEXT NOT NULL,
    source  TEXT NOT NULL CHECK (source IN ('organizer', 'volunteer', 'crowd', 'results_late', 'sim')),
    detail  TEXT
);

-- ---------- Judges and results ----------
CREATE TABLE IF NOT EXISTS judges (
    judge_id       INTEGER PRIMARY KEY,
    comp_id        INTEGER REFERENCES competitions(comp_id),
    label          TEXT NOT NULL,           -- J1..J7
    full_name      TEXT,
    source_system  TEXT NOT NULL DEFAULT 'mock',
    source_id      TEXT,
    last_synced_at TEXT
);

CREATE TABLE IF NOT EXISTS event_judges (
    event_id INTEGER NOT NULL REFERENCES events(event_id),
    round_id INTEGER REFERENCES rounds(round_id),
    judge_id INTEGER NOT NULL REFERENCES judges(judge_id)
);

CREATE TABLE IF NOT EXISTS callback_marks (
    round_id       INTEGER NOT NULL REFERENCES rounds(round_id),
    entry_id       INTEGER NOT NULL REFERENCES entries(entry_id),
    judge_id       INTEGER NOT NULL REFERENCES judges(judge_id),
    marked         INTEGER NOT NULL,
    source_system  TEXT NOT NULL DEFAULT 'mock',
    source_id      TEXT,
    last_synced_at TEXT,
    PRIMARY KEY (round_id, entry_id, judge_id)
);

CREATE TABLE IF NOT EXISTS round_results (
    round_id       INTEGER NOT NULL REFERENCES rounds(round_id),
    entry_id       INTEGER NOT NULL REFERENCES entries(entry_id),
    total_marks    INTEGER NOT NULL,
    advanced       INTEGER NOT NULL,
    posted_at      TEXT,
    source_system  TEXT NOT NULL DEFAULT 'mock',
    source_id      TEXT,
    last_synced_at TEXT,
    PRIMARY KEY (round_id, entry_id)
);

CREATE TABLE IF NOT EXISTS final_marks (
    round_id        INTEGER NOT NULL REFERENCES rounds(round_id),
    entry_id        INTEGER NOT NULL REFERENCES entries(entry_id),
    judge_id        INTEGER NOT NULL REFERENCES judges(judge_id),
    placement_given INTEGER NOT NULL,
    source_system   TEXT NOT NULL DEFAULT 'mock',
    source_id       TEXT,
    last_synced_at  TEXT,
    PRIMARY KEY (round_id, entry_id, judge_id)
);

CREATE TABLE IF NOT EXISTS final_results (
    entry_id         INTEGER PRIMARY KEY REFERENCES entries(entry_id),
    event_id         INTEGER NOT NULL REFERENCES events(event_id),
    final_place      INTEGER,               -- published official place, null if not a finalist
    field_size       INTEGER NOT NULL,      -- couples in the event's largest round
    round_reached    TEXT NOT NULL,         -- Final / Semifinal / Quarterfinal / First Round
    placement_bucket TEXT NOT NULL
                     CHECK (placement_bucket IN ('1st', '2nd', '3rd', 'final', 'semifinal', 'quarterfinal', 'no_callback')),
    posted_at        TEXT,
    source_system    TEXT NOT NULL DEFAULT 'mock',
    source_id        TEXT,
    last_synced_at   TEXT
);

-- ---------- Notifications and demo ----------
CREATE TABLE IF NOT EXISTS notifications (
    notification_id INTEGER PRIMARY KEY,
    profile_id      INTEGER NOT NULL REFERENCES dancer_profiles(profile_id),
    category        TEXT NOT NULL CHECK (category IN ('heats', 'partners', 'results', 'registration')),
    type            TEXT NOT NULL,
    payload_json    TEXT NOT NULL DEFAULT '{}',
    created_at      TEXT NOT NULL,
    read_at         TEXT
);
CREATE INDEX IF NOT EXISTS idx_notif_profile ON notifications(profile_id);
CREATE INDEX IF NOT EXISTS idx_final_results_event ON final_results(event_id);
CREATE INDEX IF NOT EXISTS idx_round_results_entry ON round_results(entry_id);
CREATE INDEX IF NOT EXISTS idx_rounds_event ON rounds(event_id);

CREATE TABLE IF NOT EXISTS notification_prefs (
    profile_id INTEGER NOT NULL REFERENCES dancer_profiles(profile_id),
    type       TEXT NOT NULL,
    enabled    INTEGER NOT NULL DEFAULT 1,
    PRIMARY KEY (profile_id, type)
);

CREATE TABLE IF NOT EXISTS demo_state (
    key   TEXT PRIMARY KEY,                 -- stage, sim_clock, live_comp_id, ...
    value TEXT
);

-- Last alerted ETA / on-deck level per dancer and heat, so delay alerts fire only on
-- 10+ minute shifts or newly crossed on-deck thresholds (SPEC 6.2).
CREATE TABLE IF NOT EXISTS eta_alerts (
    profile_id  INTEGER NOT NULL REFERENCES dancer_profiles(profile_id),
    heat_id     INTEGER NOT NULL REFERENCES heats(heat_id),
    last_eta    TEXT,
    on_deck_min INTEGER,                    -- smallest heats-away threshold already alerted (5 or 2)
    PRIMARY KEY (profile_id, heat_id)
);

-- ---------- Mock source (stand-in for an O2CM-style results export) ----------
-- Only core/adapters/mock.py reads these. Pages never do (adapter boundary).
CREATE TABLE IF NOT EXISTS mock_source_judges (
    comp_code  TEXT NOT NULL,
    judge_no   INTEGER NOT NULL,
    judge_name TEXT,
    PRIMARY KEY (comp_code, judge_no)
);

CREATE TABLE IF NOT EXISTS mock_source_marks (
    row_id      INTEGER PRIMARY KEY,
    comp_code   TEXT NOT NULL,
    event_title TEXT NOT NULL,              -- e.g. 'Collegiate Silver Latin Cha Cha'
    round_title TEXT NOT NULL,              -- 'Quarter-Final' / 'Semi-Final' / 'Final'
    couple_no   INTEGER NOT NULL,
    judge_no    INTEGER NOT NULL,
    mark        TEXT NOT NULL,              -- callbacks: 'X' or ''; finals: placement '1'..'n'
    posted_at   TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_msm ON mock_source_marks(comp_code, event_title, round_title);

CREATE TABLE IF NOT EXISTS mock_source_summary (
    comp_code   TEXT NOT NULL,
    event_title TEXT NOT NULL,
    round_title TEXT NOT NULL,
    couple_no   INTEGER NOT NULL,
    total       INTEGER,                    -- callback marks received
    recalled    INTEGER,                    -- published recall to the next round
    place       INTEGER,                    -- published official place (finals)
    posted_at   TEXT NOT NULL,
    PRIMARY KEY (comp_code, event_title, round_title, couple_no)
);

-- Setup Wizard step 3: rings per style, day start, lunch, heat length (JSON). The heat list
-- itself is drafted from entries after registration closes (core/schedule.py).
CREATE TABLE IF NOT EXISTS comp_schedule_config (
    comp_id     INTEGER PRIMARY KEY REFERENCES competitions(comp_id),
    config_json TEXT NOT NULL
);
