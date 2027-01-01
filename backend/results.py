"""Read VTU result sheets into course rows.

PDFs with real text are parsed here, exactly and offline. Photos and scans go to
the vision model (vision.py).
"""
import io
import re

import fitz
from PIL import Image, ImageOps

import usn
import vision

MAX_PAGES = 6
MAX_PIXELS = 40_000_000
Image.MAX_IMAGE_PIXELS = MAX_PIXELS

CODE = re.compile(r"^B[A-Z]{2,7}[0-9]{3}[A-Z]?$")
STATUS = {"P", "F", "A", "W", "X", "NE"}


class UnreadableFile(ValueError):
    pass


def _row(code, internal, external, total, result, semester):
    """One subject row, marked unreadable unless the marks add up."""
    code = re.sub(r"\s", "", str(code or "")).upper()
    marks_ok = (all(type(v) is int and v >= 0 for v in (internal, external, total))
                and internal + external == total <= 200)
    if not CODE.match(code) or not marks_ok or result not in STATUS:
        return {"code": code[:12] or "A row", "unreadable": True}
    if type(semester) is not int or not 1 <= semester <= 8:
        semester = int(re.search(r"\d{3}", code)[0][0])
    return {"code": code, "internal": internal, "external": external, "total": total,
            "result": result, "semester": semester, "unreadable": False}


def _reval(code, internal, old, old_result, final, final_result, semester):
    """A revaluation row lists external marks before and after: one attempt for each.

    evaluate() then counts the greater one.
    """
    attempts = []
    for external, result in ((old, old_result), (final, final_result)):
        total = internal + external if type(internal) is int and type(external) is int else None
        if total is not None and total > 100:
            total = None
        row = _row(code, internal, external, total, result, semester)
        if not row["unreadable"]:
            attempts.append({**row, "reval": True})
    return attempts or [{"code": str(code)[:12], "unreadable": True}]


def parse_words(words):
    """Rows from a text page's words: (x0, y0, x1, y1, text, ...)."""
    words = [(w[0], (w[1] + w[3]) / 2, w[3] - w[1], w[4]) for w in words]
    headings = []
    for x, y, height, text in words:
        if text.lower().startswith("semester"):
            line = " ".join(w[3] for w in sorted(words) if abs(w[1] - y) < height * 0.7)
            if m := re.search(r"semester\s*:?\s*([1-8])", line, re.I):
                headings.append((y, int(m[1])))
    revaluation = any(w[3] == "RV" for w in words)
    rows = []
    for x, y, height, text in sorted(words, key=lambda w: w[1]):
        if not CODE.match(text):
            continue
        line = sorted(w for w in words if w[0] > x and abs(w[1] - y) < height * 0.7)
        semester = next((s for hy, s in reversed(headings) if hy < y), None)
        if revaluation:
            # internal, old, result, RV, result, final, result
            cells = [int(t) if t.isdigit() else t for *_, t in line
                     if (t.isdigit() and len(t) <= 3) or t in STATUS]
            cells += [None] * 7
            internal, old, old_result, rv, rv_result, final, final_result = cells[:7]
            rows += _reval(text, internal, old, old_result, final, final_result or rv_result, semester)
            continue
        numbers, status = [], None
        for w in line:
            if w[3].isdigit() and len(w[3]) <= 3:
                numbers.append(int(w[3]))
            elif w[3] in STATUS and len(numbers) >= 3:
                status = w[3]
                break  # stop before the date column
        internal, external, total = numbers[-3:] if len(numbers) >= 3 else (None, None, None)
        rows.append(_row(text, internal, external, total, status, semester))
    return rows


def _jpeg(image):
    image.thumbnail((2000, 2000))
    out = io.BytesIO()
    image.save(out, "JPEG", quality=90)
    return out.getvalue()


def _from_model(jpeg):
    found = vision.read(jpeg)
    rows = []
    for r in (r for r in found["rows"] if isinstance(r, dict)):
        if "old" in r or "final" in r:
            rows += _reval(r.get("code"), r.get("internal"), r.get("old"), r.get("old_result"),
                           r.get("final"), r.get("final_result"), r.get("semester"))
        else:
            rows.append(_row(r.get("code"), r.get("internal"), r.get("external"), r.get("total"),
                             r.get("result"), r.get("semester")))
    return rows, usn.read(str(found.get("usn") or ""))


def _page_image(page):
    zoom = min(3.0, 2000 / max(page.rect.width, page.rect.height))
    pm = page.get_pixmap(matrix=fitz.Matrix(zoom, zoom))
    return _jpeg(Image.frombytes("RGB", (pm.width, pm.height), pm.samples))


def _parse_pdf(data):
    try:
        doc = fitz.open(stream=data, filetype="pdf")
    except Exception as exc:
        raise UnreadableFile("This PDF is damaged and cannot be opened.") from exc
    if doc.needs_pass:
        raise UnreadableFile("This PDF is password protected.")
    if doc.page_count > MAX_PAGES:
        raise UnreadableFile(f"PDF has more than {MAX_PAGES} pages.")
    rows, student, scanned = [], None, []
    for page in doc:
        rows += parse_words(page.get_text("words"))
        text = page.get_text()
        if not student and (m := usn.PATTERN.search(text)):
            student = usn.read(m[0])
        if len(text.strip()) < 100 and page.get_images():
            scanned.append(page)
    # a sheet whose text holds no rows at all is read as pictures
    for page in scanned if rows else list(doc):
        found, who = _from_model(_page_image(page))
        rows += found
        student = student or who
    return rows, student


def parse(data):
    """File bytes -> (rows, USN details or None)."""
    if data[:5] == b"%PDF-":
        return _parse_pdf(data)
    try:
        image = Image.open(io.BytesIO(data))
        if image.width * image.height > MAX_PIXELS:
            raise UnreadableFile("Image is too large.")
        image = ImageOps.exif_transpose(image).convert("RGB")
    except UnreadableFile:
        raise
    except Exception as exc:
        raise UnreadableFile("Upload a PDF, JPG, PNG or WebP file.") from exc
    return _from_model(_jpeg(image))
