-- LifeSaver / CloudSmiths database schema (SQLite).
-- Applied idempotently on every start-up; see db.py for the small migrations.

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
    created_at          TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS receivers (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    name          TEXT NOT NULL,
    email         TEXT NOT NULL UNIQUE,
    password      TEXT NOT NULL,
    contact       TEXT NOT NULL,
    hospital_name TEXT NOT NULL,
    blood_group   TEXT,                 -- blood group the receiver needs
    latitude      REAL NOT NULL,
    longitude     REAL NOT NULL,
    created_at    TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS hospitals (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    hospital_id TEXT NOT NULL UNIQUE,
    name        TEXT NOT NULL,
    email       TEXT NOT NULL UNIQUE,
    password    TEXT NOT NULL,
    contact     TEXT NOT NULL,
    latitude    REAL NOT NULL,
    longitude   REAL NOT NULL,
    created_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS requests (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    donor_id    INTEGER NOT NULL REFERENCES donors(id)    ON DELETE CASCADE,
    receiver_id INTEGER NOT NULL REFERENCES receivers(id) ON DELETE CASCADE,
    status      TEXT    NOT NULL DEFAULT 'pending'
                CHECK (status IN ('pending', 'accepted', 'rejected')),
    created_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (donor_id, receiver_id)
);

CREATE INDEX IF NOT EXISTS idx_donors_blood_group    ON donors(blood_group);
CREATE INDEX IF NOT EXISTS idx_requests_donor        ON requests(donor_id);
CREATE INDEX IF NOT EXISTS idx_requests_receiver     ON requests(receiver_id);
