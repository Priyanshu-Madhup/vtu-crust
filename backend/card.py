"""The downloadable SGPA/CGPA card: a summary page, then the working behind every number.

It is the student's own calculation, not a VTU document, and says so on every page.
"""
import io
from datetime import date
from functools import lru_cache
from pathlib import Path

import fitz
from PIL import Image

import grading

LOGO = Path(__file__).resolve().parent / "assets" / "logo.png"
WIDTH, HEIGHT = 595, 842  # A4 in points
LEFT, RIGHT, BOTTOM = 44, WIDTH - 44, 776
BLACK, WHITE, GREY, LINE = (0, 0, 0), (1, 1, 1), (0.42, 0.42, 0.42), (0.84, 0.84, 0.84)
REGULAR, BOLD = "helv", "hebo"
NOTICE = "Unofficial. Calculated by VTU Crust, not issued by VTU. The official VTU grade card is the final word."


@lru_cache
def _watermark():
    logo = Image.open(LOGO).convert("RGBA")
    logo.putalpha(logo.getchannel("A").point(lambda a: a * 16 // 255))
    out = io.BytesIO()
    logo.save(out, "PNG")
    return out.getvalue()


def _mark(value):
    return "-" if value is None else value  # grade cards carry no marks


def _clean(value):
    # the built-in PDF fonts only cover Latin-1
    return str(value).encode("latin-1", "replace").decode("latin-1")


def _fit(value, size, width, font=REGULAR):
    value = _clean(value)
    if fitz.get_text_length(value, font, size) <= width:
        return value
    while value and fitz.get_text_length(value + "...", font, size) > width:
        value = value[:-1]
    return value.rstrip() + "..."


def _text(page, x, y, value, size=10, font=REGULAR, color=BLACK, align="left"):
    value = _clean(value)
    if align != "left":
        length = fitz.get_text_length(value, font, size)
        x -= length if align == "right" else length / 2
    page.insert_text((x, y), value, fontname=font, fontsize=size, color=color)


def _rule(page, y, color=LINE, width=0.7):
    page.draw_line((LEFT, y), (RIGHT, y), color=color, width=width)


def _page(doc, heading):
    page = doc.new_page(width=WIDTH, height=HEIGHT)
    page.insert_image(fitz.Rect(87, 250, WIDTH - 87, 592), stream=_watermark())
    page.insert_image(fitz.Rect(LEFT, 30, LEFT + 42, 62), filename=str(LOGO))
    _text(page, LEFT + 50, 52, "VTU Crust", 16, BOLD)
    _text(page, RIGHT, 45, heading, 11, BOLD, align="right")
    _text(page, RIGHT, 59, "2022 scheme", 9, color=GREY, align="right")
    _rule(page, 72, BLACK, 1.4)
    _rule(page, 796)
    _text(page, LEFT, 811, NOTICE, 7.5, color=GREY)
    return page


MARKS = ((LEFT + 3, "Code", "left"), (106, "Subject", "left"), (346, "Internal", "right"),
         (385, "External", "right"), (420, "Total", "right"), (454, "Grade", "right"),
         (492, "Points", "right"), (RIGHT - 3, "Credits", "right"))


def _summary(doc, title, student, semesters, courses, cgpa):
    """The card itself: who, the result, and every subject with its marks."""
    page = _page(doc, title)
    _text(page, LEFT, 106, title, 22, BOLD)

    y = 132
    for label, value in (("Name", student.get("name")), ("USN", student.get("usn")),
                         ("College", student.get("college")),
                         ("Branch", (student.get("branch") or "").replace("(", " (").replace("  ", " "))):
        _text(page, LEFT, y, label, 9, color=GREY)
        _text(page, LEFT + 60, y, _fit(value or "Not given", 10.5, RIGHT - LEFT - 60), 10.5)
        y += 17

    page.draw_rect(fitz.Rect(LEFT, 196, RIGHT, 272), color=BLACK, fill=BLACK, radius=0.12)
    _text(page, LEFT + 20, 217, "SGPA" if len(semesters) == 1 else "CGPA", 10, color=WHITE)
    _text(page, LEFT + 19, 259, "NA" if cgpa is None else f"{cgpa:.2f}", 40, BOLD, WHITE)
    earned = sum(c["credits"] for c in courses if c["points"] > 0)
    backlogs = sum(c["points"] == 0 for c in courses)
    percentage = "NA" if cgpa is None else f"{cgpa * 10:.1f}%"
    for x, label, value in ((210, "Percentage", percentage), (335, "Credits earned", earned),
                            (450, "To clear", backlogs)):
        _text(page, x, 224, label, 9, color=WHITE)
        _text(page, x, 255, value, 22, BOLD, WHITE)

    y = 300

    def head():
        nonlocal y
        for x, label, align in MARKS:
            _text(page, x, y, label, 8, BOLD, align=align)
        _rule(page, y + 5, BLACK, 0.9)
        y += 19

    for semester in semesters:
        if y + 20 + 19 + 17 * 3 > BOTTOM:
            page, y = _page(doc, title), 106
        _text(page, LEFT, y, f"Semester {semester['semester']}", 12, BOLD)
        _text(page, RIGHT, y, f"SGPA {semester['sgpa']:.2f}   |   {semester['credits']} credits", 10,
              BOLD, align="right")
        y += 19
        head()
        for course in semester["courses"]:
            if y + 17 > BOTTOM:
                page, y = _page(doc, title), 106
                head()
            total = f"{_mark(course['total'])}{'*' if course['edited'] else ''}"
            if course["improved_from"] is not None:
                total = f"R {total}"
            row = (course["code"], _fit(course["title"] or "", 8.5, 198), _mark(course["internal"]),
                   _mark(course["external"]), total, course["grade"], course["points"], course["credits"])
            for index, ((x, _, align), value) in enumerate(zip(MARKS, row)):
                _text(page, x, y, value, 8.5, BOLD if index == 4 else REGULAR, align=align)
            _rule(page, y + 5)
            y += 16.5
        y += 20

    if y + 40 > BOTTOM:
        page, y = _page(doc, title), 106
    notes = []
    edited = sum(c["edited"] for c in courses)
    if edited:
        notes.append(f"* {edited} subject(s) have marks typed in by the student, not read from a result sheet.")
    if any(c["improved_from"] is not None for c in courses):
        notes.append("R The better of two attempts counts (revaluation or makeup).")
    notes.append(f"Made on {date.today():%d %B %Y}. The calculation sheet follows.")
    for note in notes:
        _text(page, LEFT, y, note, 8.5, color=GREY)
        y += 13


COLUMNS = ((LEFT + 4, "Code", "left"), (122, "Subject", "left"), (338, "Marks", "right"),
           (374, "Grade", "right"), (408, "Points", "right"), (450, "Credits", "right"),
           (RIGHT - 4, "Credits x points", "right"))


def _sheet(doc, semesters, courses, cgpa):
    heading = "Calculation sheet"
    page, y = _page(doc, heading), 106

    def room(height):
        nonlocal page, y
        if y + height > BOTTOM:
            page, y = _page(doc, heading), 106

    _text(page, LEFT, y, "How each number is worked out", 16, BOLD)
    y += 22
    for line in ("Grade points come from total marks, or from the grade card. A failed or absent subject gets 0.",
                 "SGPA = total of (credits x grade points) in a semester, divided by that semester's credits.",
                 "CGPA = the same total over all the semesters on this card, divided by all their credits.",
                 "Both are rounded to two decimal places. Percentage = CGPA x 10."):
        _text(page, LEFT, y, line, 9.5)
        y += 15
    scale = grading.connect().execute("SELECT letter, min_marks, points FROM grades ORDER BY min_marks DESC")
    y += 8
    x = LEFT
    for letter, minimum, points in scale:
        if points:
            page.draw_rect(fitz.Rect(x, y, x + 62, y + 32), color=LINE, radius=0.18)
            _text(page, x + 31, y + 14, f"{letter} = {points}", 10, BOLD, align="center")
            _text(page, x + 31, y + 26, f"{minimum}+ marks", 7.5, color=GREY, align="center")
            x += 66
    y += 62

    totals = []
    for semester in semesters:
        room(20 + 22 + 17 * 3)
        _text(page, LEFT, y, f"Semester {semester['semester']}", 13, BOLD)
        y += 20
        head = True
        for course in semester["courses"]:
            if y + 17 > BOTTOM:
                room(BOTTOM)
                head = True
            if head:
                for x, label, align in COLUMNS:
                    _text(page, x, y, label, 8.5, BOLD, align=align)
                _rule(page, y + 5, BLACK, 0.9)
                y += 20
                head = False
            marks = f"{_mark(course['total'])}{'*' if course['edited'] else ''}"
            if course["improved_from"] is not None:
                marks = f"R {marks}"
            row = (course["code"], _fit(course["title"] or "", 9, 180), marks, course["grade"],
                   course["points"], course["credits"], course["credits"] * course["points"])
            for (x, _, align), value in zip(COLUMNS, row):
                _text(page, x, y, value, 9, align=align)
            _rule(page, y + 5)
            y += 17
        credits = semester["credits"]
        points = sum(c["credits"] * c["points"] for c in semester["courses"])
        totals.append((points, credits))
        room(40)
        page.draw_rect(fitz.Rect(LEFT, y - 7, RIGHT, y + 17), color=None, fill=(0.93, 0.93, 0.93), radius=0.2)
        _text(page, LEFT + 8, y + 9, f"SGPA = {points} ÷ {credits} = {semester['sgpa']:.2f}", 11, BOLD)
        _text(page, RIGHT - 8, y + 9, f"Credits {credits}, credit points {points}", 9, align="right")
        y += 46

    points, credits = sum(p for p, _ in totals), sum(c for _, c in totals)
    room(108)
    panel = fitz.Rect(LEFT, y - 6, RIGHT, y + 84)
    page.draw_rect(panel, color=BLACK, fill=BLACK, radius=0.1)
    label = "SGPA" if len(semesters) == 1 else "CGPA"
    above = " + ".join(str(p) for p, _ in totals)
    below = " + ".join(str(c) for _, c in totals)
    working = f"{label} = ({above}) ÷ ({below})" if len(totals) > 1 else f"{label} = {above} ÷ {below}"
    _text(page, LEFT + 18, y + 18, working, 11, color=WHITE)
    if cgpa is not None:
        _text(page, LEFT + 18, y + 45, f"= {points} ÷ {credits} = {cgpa:.2f}", 18, BOLD, WHITE)
        _text(page, LEFT + 18, y + 68, f"Percentage = {cgpa:.2f} x 10 = {cgpa * 10:.1f}%", 11, color=WHITE)
    y += 104
    notes = []
    if any(c["edited"] for c in courses):
        notes.append("* Marks typed in by the student, not read from a result sheet.")
    if any(c["improved_from"] is not None for c in courses):
        notes.append("R The better of two attempts counts (revaluation or makeup).")
    for note in notes:
        room(14)
        _text(page, LEFT, y, note, 8.5, color=GREY)
        y += 13


def build(student, semesters):
    """PDF bytes for the chosen semesters, as evaluated by main.evaluate."""
    courses = [c for s in semesters for c in s["courses"]]
    cgpa = grading.average(courses)
    numbers = ", ".join(str(s["semester"]) for s in semesters)
    title = (f"SGPA card, semester {numbers}" if len(semesters) == 1
             else f"CGPA card, semesters {numbers}")
    doc = fitz.open()
    _summary(doc, title, student, semesters, courses, cgpa)
    _sheet(doc, semesters, courses, cgpa)
    doc.set_metadata({"title": f"VTU Crust {title} (unofficial)"})
    return doc.tobytes(deflate=True, garbage=3)
