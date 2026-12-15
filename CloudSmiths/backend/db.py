"""SQLite helpers: connection handling, schema creation and in-place migrations."""

import os
import sqlite3

from flask import current_app, g

CLOUDSMITHS_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCHEMA_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'schema.sql')


def default_database_path():
    """Where the SQLite file lives.

    * ``DATABASE_PATH`` always wins (e.g. a mounted volume in Docker).
    * On Vercel the deployed bundle is read-only, so only ``/tmp`` is writable and the
      data there is ephemeral.
    * Locally the file goes to ``CloudSmiths/data/`` (git-ignored).
    """
    if os.environ.get('DATABASE_PATH'):
        return os.environ['DATABASE_PATH']
    if os.environ.get('VERCEL'):
        return '/tmp/blood_donation.db'
    return os.path.join(CLOUDSMITHS_DIR, 'data', 'blood_donation.db')


def connect(path):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    conn = sqlite3.connect(path, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute('PRAGMA foreign_keys = ON')
    return conn


def get_db():
    """Per-request connection, stored on the application context."""
    if 'db' not in g:
        g.db = connect(current_app.config['DATABASE'])
    return g.db


def close_db(_exc=None):
    db = g.pop('db', None)
    if db is not None:
        db.close()


def init_db(path):
    """Create tables/indexes if missing and apply migrations. Safe to run repeatedly."""
    conn = connect(path)
    try:
        # Migrate first: the schema creates indexes on columns that older databases lack.
        _migrate(conn)
        with open(SCHEMA_PATH, encoding='utf-8') as fh:
            conn.executescript(fh.read())
        conn.commit()
    finally:
        conn.close()


def _columns(conn, table):
    return {row['name'] for row in conn.execute(f'PRAGMA table_info({table})')}


def _table_exists(conn, table):
    return conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",
                        (table,)).fetchone() is not None


def _add_column_if_missing(conn, table, column, definition):
    if _table_exists(conn, table) and column not in _columns(conn, table):
        conn.execute(f'ALTER TABLE {table} ADD COLUMN {column} {definition}')


def _migrate(conn):
    """Bring databases created by earlier versions up to the current schema.

    Runs before schema.sql. Missing tables are skipped here and created by the schema.
    """
    _add_column_if_missing(conn, 'receivers', 'blood_group', 'TEXT')
    _add_column_if_missing(conn, 'donors', 'is_available', 'INTEGER NOT NULL DEFAULT 1')
    _add_column_if_missing(conn, 'hospitals', 'address', 'TEXT')
    _add_column_if_missing(conn, 'hospitals', 'facility_type', "TEXT NOT NULL DEFAULT 'hospital'")
    # The old one-donor-per-row "requests" table is superseded by blood_requests and
    # request_responses. Keep its rows under a new name rather than dropping them.
    if _table_exists(conn, 'requests') and not _table_exists(conn, 'legacy_requests'):
        conn.execute('ALTER TABLE requests RENAME TO legacy_requests')
