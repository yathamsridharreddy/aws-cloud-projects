-- LifeLink / CloudSmiths database schema (SQLite).
-- Applied idempotently on every start-up; schema drift is handled in db.py.

CREATE TABLE IF NOT EXISTS donors (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    name                TEXT    NOT NULL,
    email               TEXT    NOT NULL UNIQUE,
    password            TEXT    NOT NULL,
    contact             TEXT    NOT NULL,
    blood_group         TEXT    NOT NULL,
    age                 INTEGER NOT NULL,
    latitude            REAL    NOT NULL,
    longitude           REAL    NOT NULL,
    last_donation_month TEXT,
    is_available        INTEGER NOT NULL DEFAULT 1,   -- donors can pause matching
    created_at          TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS receivers (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    name          TEXT NOT NULL,
    email         TEXT NOT NULL UNIQUE,
    password      TEXT NOT NULL,
    contact       TEXT NOT NULL,
    hospital_name TEXT NOT NULL,
    blood_group   TEXT,                 -- optional default group for searches
    latitude      REAL NOT NULL,
    longitude     REAL NOT NULL,
    created_at    TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS hospitals (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    hospital_id   TEXT NOT NULL UNIQUE,
    name          TEXT NOT NULL,
    email         TEXT NOT NULL UNIQUE,
    password      TEXT NOT NULL,
    contact       TEXT NOT NULL,
    address       TEXT,
    facility_type TEXT NOT NULL DEFAULT 'hospital' CHECK (facility_type IN ('hospital', 'blood_bank')),
    latitude      REAL NOT NULL,
    longitude     REAL NOT NULL,
    created_at    TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- A recipient's request for blood: group, quantity, urgency and date.
CREATE TABLE IF NOT EXISTS blood_requests (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    receiver_id INTEGER NOT NULL REFERENCES receivers(id) ON DELETE CASCADE,
    blood_group TEXT    NOT NULL,
    units       INTEGER NOT NULL CHECK (units BETWEEN 1 AND 10),
    urgency     TEXT    NOT NULL CHECK (urgency IN ('normal', 'urgent', 'critical')),
    needed_by   TEXT,                   -- YYYY-MM-DD, optional
    notes       TEXT,
    status      TEXT    NOT NULL DEFAULT 'open'
                CHECK (status IN ('open', 'fulfilled', 'cancelled')),
    latitude    REAL    NOT NULL,       -- where the donors are matched from
    longitude   REAL    NOT NULL,
    created_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- One row per donor that was matched to a request, and their answer.
CREATE TABLE IF NOT EXISTS request_responses (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    request_id   INTEGER NOT NULL REFERENCES blood_requests(id) ON DELETE CASCADE,
    donor_id     INTEGER NOT NULL REFERENCES donors(id) ON DELETE CASCADE,
    status       TEXT    NOT NULL DEFAULT 'pending'
                 CHECK (status IN ('pending', 'accepted', 'rejected')),
    distance_km  REAL    NOT NULL,
    created_at   TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    responded_at TIMESTAMP,
    UNIQUE (request_id, donor_id)
);

-- In-app notifications (mirrors the SNS alerts so they are visible in the app too).
CREATE TABLE IF NOT EXISTS notifications (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    user_role  TEXT    NOT NULL,
    user_id    INTEGER NOT NULL,
    message    TEXT    NOT NULL,
    link       TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    read_at    TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_donors_blood_group ON donors(blood_group);
CREATE INDEX IF NOT EXISTS idx_donors_available   ON donors(is_available);
CREATE INDEX IF NOT EXISTS idx_requests_receiver  ON blood_requests(receiver_id);
CREATE INDEX IF NOT EXISTS idx_responses_request  ON request_responses(request_id);
CREATE INDEX IF NOT EXISTS idx_responses_donor    ON request_responses(donor_id);
CREATE INDEX IF NOT EXISTS idx_notifications_user ON notifications(user_role, user_id);
