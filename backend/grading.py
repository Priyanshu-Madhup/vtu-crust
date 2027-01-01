"""Credits, grade points and SGPA/CGPA from data/vtu.db (VTU 2022 scheme)."""
import re
import sqlite3
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

DB = Path(__file__).resolve().parent / "data" / "vtu.db"


def connect():
    return sqlite3.connect(DB)


def course(con, code, branch=None):
    """(credits, branch_dependent) for a course code; credits is None if unknown.

    A few common courses carry different credits in different branches, which is
    only resolved when the branch name is given.
    """
    code = code.strip().upper()
    if branch:
        row = con.execute("SELECT c.credits FROM courses c JOIN programs p ON p.id = c.program_id "
                          "WHERE p.name=? AND c.code=?", (branch, code)).fetchone()
        if row:
            return row[0], False
    row = con.execute("SELECT credits, conflicting FROM course_lookup WHERE code=?", (code,)).fetchone()
    if row:
        return row[0], bool(row[1])
    # an elective option that is not listed takes the credits of its slot, e.g. BCS515x
    option = re.fullmatch(r"([A-Z]+?)L?(\d{3})[A-Z]", code)
    if option:
        row = con.execute("SELECT credits FROM courses WHERE code=? AND is_slot=1",
                          (option[1] + option[2] + "X",)).fetchone()
        if row:
            return row[0], False
    return None, False


def title(con, code):
    """Subject name, or None."""
    row = con.execute("SELECT title FROM course_lookup WHERE code=?", (code,)).fetchone()
    return row[0] if row else None


def letter_and_points(con, total, result):
    """Grade for a course. Anything other than a pass scores 0 points."""
    if result != "P":
        return "F", 0
    return con.execute("SELECT letter, points FROM grades WHERE min_marks<=? ORDER BY min_marks DESC LIMIT 1",
                       (total,)).fetchone()


def letter_for(con, points):
    """The letter a grade point stands for."""
    row = con.execute("SELECT letter FROM grades WHERE points=?", (points,)).fetchone()
    return row[0] if row and points else "F"


def average(courses):
    """Credit-weighted grade point average, rounded to 2 places, or None."""
    credits = sum(c["credits"] for c in courses)
    if not credits:
        return None
    points = sum(c["credits"] * c["points"] for c in courses)
    return float((Decimal(points) / Decimal(credits)).quantize(Decimal("0.01"), ROUND_HALF_UP))
