"""Users, saved progress and scores (SQLite, standard library).  Owner: Umaima

Passwords are NEVER stored: only a salted hash (werkzeug.security, installed with Flask).
"""
import json
import re
import sqlite3
import time
from contextlib import closing
from pathlib import Path

from werkzeug.security import check_password_hash, generate_password_hash

DB_PATH = Path(__file__).with_name("escape_room.db")   # tests change this
USER_RE = re.compile(r"^[A-Za-z0-9_]{3,20}$")
_DUMMY_HASH = generate_password_hash("not-a-real-password")


def _connect():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    with closing(_connect()) as conn, conn:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT NOT NULL UNIQUE COLLATE NOCASE,
                pw_hash TEXT NOT NULL,
                created REAL NOT NULL
            );
            CREATE TABLE IF NOT EXISTS progress (
                user_id INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
                data TEXT NOT NULL,
                updated REAL NOT NULL
            );
            CREATE TABLE IF NOT EXISTS scores (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                seconds INTEGER NOT NULL,
                hints INTEGER NOT NULL,
                finished REAL NOT NULL
            );
        """)


def create_user(username, password):
    """Return the new user id, or raise ValueError with a message for the player."""
    if not isinstance(username, str) or not USER_RE.match(username):
        raise ValueError("Username must be 3-20 letters, digits or underscore.")
    if not isinstance(password, str) or not 6 <= len(password) <= 128:
        raise ValueError("Password must be 6 to 128 characters.")
    try:
        with closing(_connect()) as conn, conn:
            cur = conn.execute("INSERT INTO users (username, pw_hash, created) VALUES (?, ?, ?)",
                               (username, generate_password_hash(password), time.time()))
            return cur.lastrowid
    except sqlite3.IntegrityError:
        raise ValueError("That username is already taken.")


def check_login(username, password):
    """Return the user id, or None. Takes the same time for unknown users."""
    row = None
    if isinstance(username, str) and isinstance(password, str):
        with closing(_connect()) as conn:
            row = conn.execute("SELECT id, pw_hash FROM users WHERE username = ?", (username,)).fetchone()
    if row is None:
        check_password_hash(_DUMMY_HASH, password if isinstance(password, str) else "")
        return None
    return row["id"] if check_password_hash(row["pw_hash"], password) else None


def get_username(user_id):
    with closing(_connect()) as conn:
        row = conn.execute("SELECT username FROM users WHERE id = ?", (user_id,)).fetchone()
    return row["username"] if row else None


def save_progress(user_id, data):
    with closing(_connect()) as conn, conn:
        conn.execute("INSERT INTO progress (user_id, data, updated) VALUES (?, ?, ?) "
                     "ON CONFLICT(user_id) DO UPDATE SET data = excluded.data, updated = excluded.updated",
                     (user_id, json.dumps(data), time.time()))


def load_progress(user_id):
    with closing(_connect()) as conn:
        row = conn.execute("SELECT data FROM progress WHERE user_id = ?", (user_id,)).fetchone()
    if not row:
        return None
    try:
        data = json.loads(row["data"])
    except ValueError:
        return None
    return data if isinstance(data, dict) else None


def clear_progress(user_id):
    with closing(_connect()) as conn, conn:
        conn.execute("DELETE FROM progress WHERE user_id = ?", (user_id,))


def record_score(user_id, seconds, hints):
    with closing(_connect()) as conn, conn:
        conn.execute("INSERT INTO scores (user_id, seconds, hints, finished) VALUES (?, ?, ?, ?)",
                     (user_id, int(seconds), int(hints), time.time()))


def top_scores(limit=10):
    """Best finished runs: fastest time first, fewer hints break ties."""
    with closing(_connect()) as conn:
        rows = conn.execute("SELECT u.username, s.seconds, s.hints FROM scores s "
                            "JOIN users u ON u.id = s.user_id "
                            "ORDER BY s.seconds ASC, s.hints ASC LIMIT ?", (limit,)).fetchall()
    return [dict(r) for r in rows]
