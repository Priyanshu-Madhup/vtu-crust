"""Each student's extracted marks and manual edits. No files, names or emails are kept."""
import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path

FIELDS = ("code", "semester", "internal", "external", "total", "result", "reval")

SCHEMA = """
CREATE TABLE IF NOT EXISTS profiles (user_id TEXT PRIMARY KEY, usn TEXT, branch TEXT);
CREATE TABLE IF NOT EXISTS attempts (
    user_id TEXT NOT NULL, code TEXT NOT NULL, semester INTEGER NOT NULL,
    internal INTEGER NOT NULL, external INTEGER NOT NULL, total INTEGER NOT NULL,
    result TEXT NOT NULL, reval INTEGER NOT NULL,
    UNIQUE (user_id, code, semester, internal, external, result, reval));
CREATE TABLE IF NOT EXISTS edits (
    user_id TEXT NOT NULL, code TEXT NOT NULL,
    internal INTEGER NOT NULL, external INTEGER NOT NULL, result TEXT NOT NULL,
    PRIMARY KEY (user_id, code));
"""


@contextmanager
def connect():
    """A database session that commits when the block succeeds."""
    con = sqlite3.connect(os.getenv("USERS_DB") or Path(__file__).resolve().parent / "data" / "users.db")
    con.row_factory = sqlite3.Row
    try:
        con.executescript(SCHEMA)
        with con:
            yield con
    finally:
        con.close()


def profile(con, user):
    row = con.execute("SELECT usn, branch FROM profiles WHERE user_id=?", (user,)).fetchone()
    return dict(row) if row else {"usn": None, "branch": None}


def save_profile(con, user, usn, branch):
    con.execute("INSERT INTO profiles VALUES (?,?,?) ON CONFLICT(user_id) "
                "DO UPDATE SET usn=excluded.usn, branch=excluded.branch", (user, usn, branch))


def add_attempts(con, user, rows):
    """Uploading the same sheet twice changes nothing."""
    con.executemany(f"INSERT OR IGNORE INTO attempts (user_id, {', '.join(FIELDS)}) VALUES (?{', ?' * len(FIELDS)})",
                    [(user, *(row.get(f, False) for f in FIELDS)) for row in rows])


def attempts(con, user):
    return [{**dict(r), "reval": bool(r["reval"])} for r in con.execute(
        f"SELECT {', '.join(FIELDS)} FROM attempts WHERE user_id=? ORDER BY rowid", (user,))]


def edits(con, user):
    return {r["code"]: dict(r) for r in con.execute(
        "SELECT code, internal, external, result FROM edits WHERE user_id=?", (user,))}


def save_edit(con, user, code, internal, external, result):
    con.execute("INSERT INTO edits VALUES (?,?,?,?,?) ON CONFLICT(user_id, code) DO UPDATE SET "
                "internal=excluded.internal, external=excluded.external, result=excluded.result",
                (user, code, internal, external, result))


def delete_edit(con, user, code):
    con.execute("DELETE FROM edits WHERE user_id=? AND code=?", (user, code))


def delete_semester(con, user, semester):
    con.execute("DELETE FROM edits WHERE user_id=? AND code IN "
                "(SELECT code FROM attempts WHERE user_id=? AND semester=?)", (user, user, semester))
    con.execute("DELETE FROM attempts WHERE user_id=? AND semester=?", (user, semester))


def delete_user(con, user):
    for table in ("profiles", "attempts", "edits"):
        con.execute(f"DELETE FROM {table} WHERE user_id=?", (user,))
