"""SQLite helpers: connection handling, schema creation and tiny migrations."""

import os
import sqlite3

from flask import current_app, g

CLOUDSMITHS_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCHEMA_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'schema.sql')


def default_database_path():
    """Where the SQLite file lives.

    * ``DATABASE_PATH`` always wins.
    * On Vercel the deployed bundle is read-only, so only ``/tmp`` is writable.
      Data kept there is ephemeral (it is lost when the function is recycled).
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
        with open(SCHEMA_PATH, encoding='utf-8') as fh:
            conn.executescript(fh.read())
        _migrate(conn)
        conn.commit()
    finally:
        conn.close()


def _migrate(conn):
    # Databases created by the first version of the app have no receivers.blood_group.
    receiver_cols = {row['name'] for row in conn.execute('PRAGMA table_info(receivers)')}
    if 'blood_group' not in receiver_cols:
        conn.execute('ALTER TABLE receivers ADD COLUMN blood_group TEXT')
