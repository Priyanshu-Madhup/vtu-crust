"""Build backend/data/vtu.db (2022 scheme) from the scheme PDFs fetched by fetch_schemes.py.

Usage:  python build_db.py
Needs:  PyMuPDF (pip install pymupdf)
"""
import concurrent.futures as cf
import json
import re
import sqlite3
from collections import Counter, defaultdict
from pathlib import Path

import fitz

BACKEND = Path(__file__).resolve().parents[1]
PDF_DIR = BACKEND / ".cache" / "pdfs"
SOURCES = BACKEND / "data" / "sources.json"
DB = BACKEND / "data" / "vtu.db"
REPORT = BACKEND / "data" / "build_report.json"
MANUAL = BACKEND / "data" / "manual_courses.json"

CODE = re.compile(r"(?<![A-Z0-9])B[A-Z]{2,10}\d{3}[A-Za-z]?(?![A-Z0-9])")


def clean(cell):
    return " ".join((cell or "").split())


# Architecture, planning and design programmes, and circulars
EXCLUDE = re.compile(r"__(cst|CIRC\w+|\d*bdesign\w*)\.pdf$", re.I)
# Quirks of individual VTU files
PLACEHOLDER_PREFIX = {  # files that print VIII semester codes as "Bxx801x"
    "pdf__2022_3to8__58miningsch.pdf": "BMN",
    "pdf__2022_3to8__7etsch.pdf": "BTE",
}
NAMES = {
    "pdf__2022_3to8__34agrisch.pdf": "Agricultural Engineering",
    "pdf__2022_3to8__58agrisch.pdf": "Agricultural Engineering",
    "pdf__2022_3to8__34eisch.pdf": "Electronics and Instrumentation Engineering",
    "pdf__2022_3to8__58eissch.pdf": "Electronics and Instrumentation Engineering",
    "pdf__2022_3to8__vlsisch.pdf": "Electronics Engineering (VLSI Design and Technology)",
    "pdf__2022_3to8__5vlsisch.pdf": "Electronics Engineering (VLSI Design and Technology)",
    "pdf__2022_3to8__7vlsisch.pdf": "Electronics Engineering (VLSI Design and Technology)",
    "pdf__2022_3to8__smartsch.pdf": "Smart Agritech",
    "pdf__2022_3to8__58smartsch.pdf": "Smart Agritech",
    "pdf__2022syll__csesch.pdf": "First year - Computer Science stream",
    "pdf__2022syll__cvsch.pdf": "First year - Civil stream",
    "pdf__2022syll__elecsch.pdf": "First year - Electrical & Electronics stream",
    "pdf__2022syll__mechsch.pdf": "First year - Mechanical stream",
    "pdf__2022_3to8__5encsch.pdf": "Electronics and Computer Engineering",
    "pdf__2022_3to8__7encsch.pdf": "Electronics and Computer Engineering",
    "pdf__2022_3to8__enccsch.pdf": "Electronics and Computer Engineering",
    "pdf__2022_3to8__silksch.pdf": "Silk Technology",
    "pdf__2022_3to8__textsch.pdf": "Textile Technology",
    "pdf__2022_3to8__actsch.pdf": "Electronics and Communication (Advanced Communication Technology)",
}
SLASH = re.compile(r"(?<![A-Z0-9])(B)([A-Z]{2,3})/([A-Z]{2,3})(\d{3}[xX]?)")


def cell_text(page, bbox):
    """Text of a cell in which VTU has printed text on top of text.

    Each font size is read as its own layer (an 11pt code with a 9pt alternative
    code over it gives both), and glyphs drawn twice in one layer are dropped.
    """
    layers = defaultdict(list)
    for block in page.get_text("rawdict", clip=bbox)["blocks"]:
        for line in block.get("lines", []):
            for span in line["spans"]:
                kept = layers[round(span["size"])]
                for ch in span["chars"]:
                    x, y = ch["origin"]
                    if not any(c == ch["c"] and abs(x - a) < 2.5 and abs(y - b) < 2.5 for c, a, b in kept):
                        kept.append((ch["c"], x, y))
    texts = []
    for kept in layers.values():
        kept.sort(key=lambda k: (round(k[2] / 4), k[1]))
        text = "".join(k[0] for k in kept).strip()
        if text and text not in texts:
            texts.append(text)
    return " ".join(texts)


def table_rows(page, table, prefix=None):
    rows = []
    for row, geometry in zip(table.extract(), table.rows):
        fixed = []
        for raw, bbox in zip(row, geometry.cells):
            text = raw or ""
            # only short cells that look like a code can be damaged by doubling
            if bbox and len(text) < 30 and re.search(r"\d", text) and (
                    re.search(r"([A-Z])\1", text)
                    or (text.lstrip().startswith("B") and not codes_in(text))):
                text = cell_text(page, bbox) or text
            if prefix:
                text = re.sub(r"\bBxx(?=\d)", prefix, text)
            fixed.append(SLASH.sub(r"\1\2\4 \1\3\4", text))
        rows.append(fixed)
    # a course sometimes wraps: code on one row, its marks and credits on the next
    merged = []
    for row in rows:
        marks = any(clean(c) in ("50", "100", "200") for c in row)
        has_code = any(codes_in(c) for c in row if len(clean(c)) < 60)
        if merged and marks and not has_code:
            head = merged[-1]
            head_marks = any(clean(c) in ("50", "100", "200") for c in head)
            head_code = any(codes_in(c) for c in head if len(clean(c)) < 60)
            if head_code and not head_marks and not clean(row[0]).lower().startswith("total"):
                merged[-1] = [a if clean(a) else b for a, b in zip(head, row)]
                continue
        merged.append(row)
    return merged


def codes_in(cell):
    """Course codes in a table cell, tolerating line breaks inside a code."""
    text = cell or ""
    found = CODE.findall(text)
    if not found and len(text) < 20:
        found = CODE.findall(re.sub(r"\s+", "", text))
    return [c.upper() for c in found]


def slot_number(code):
    digits = re.search(r"(\d+)[A-Z]?$", code)
    return digits.group(1) if digits else None


def semester_of(code):
    number = slot_number(code)
    return int(number[0]) if number else None


def parse_credit(cell):
    text = clean(cell).replace(" ", "").upper()
    if text == "PP":
        return 0
    if re.fullmatch(r"\d{1,2}", text) and int(text) <= 24:
        return int(text)
    return None


def wants_tables(text):
    if re.search(r"Module\s*[-–:]?\s*[1I]\b", text):
        return False  # syllabus page, not a scheme table
    low = text.lower()
    return ("elective" in low or ("code" in low and "title" in low)
            or ("cie" in low and "total" in low))


def parse_pdf(source):
    doc = fitz.open(PDF_DIR / source["file"])
    main_rows, listed, totals = [], [], []
    pending = []  # main rows since the last "Total" row
    branch = None
    for page_no, page in enumerate(doc):
        text = page.get_text()
        if branch is None:
            m = re.search(r"B\.?\s?E\.?\s*(?:/\s*B\.?\s?Tech\.?)?\s+in\s+([A-Z][A-Za-z&,()\-\s]+?)"
                          r"\s*(?:Scheme|SCHEME|\(Effective|Outcome|B\.E|\d)", text)
            if m:
                branch = clean(m.group(1))
        if not wants_tables(text):
            continue
        for table in page.find_tables().tables:
            previous = None  # last main row in this table, for stacked alternatives
            for row in table_rows(page, table, PLACEHOLDER_PREFIX.get(source["file"])):
                cells = [clean(c) for c in row]
                filled = [c for c in cells if c]
                if not filled:
                    continue
                if re.match(r"(grand\s+)?total\b", filled[0], re.I) or (
                    len(filled) > 1 and filled[0].lower() == "total"
                ):
                    value = parse_credit(filled[-1])
                    if value is not None and any(r["credits"] for r in pending):
                        totals.append({"page": page_no + 1, "printed": value,
                                       "parsed": sum(r["credits"] for r in pending),
                                       "semester": pending[0]["semester"]})
                    pending = []
                    previous = None
                    continue
                code_cells = [(i, codes_in(raw)) for i, raw in enumerate(row)]
                code_cells = [(i, c) for i, c in code_cells if c and len(clean(row[i])) < 60]
                if not code_cells:
                    continue
                credit = parse_credit(filled[-1])
                has_marks = any(c.replace(" ", "") in ("50", "100", "200") for c in cells)
                if credit is not None and has_marks:
                    idx, codes = code_cells[0]
                    title = next((c for c in cells[idx + 1:] if c), "")
                    category = next((c for c in reversed(cells[:idx]) if re.search("[A-Z]", c)), "")
                    for n, code in enumerate(codes):
                        entry = {"code": code, "title": title, "credits": credit,
                                 "category": category, "semester": semester_of(code),
                                 "page": page_no + 1}
                        main_rows.append(entry)
                        if n == 0:
                            if (pending and pending[0]["semester"] != entry["semester"]
                                    and pending[-1]["page"] != entry["page"]):
                                pending = []  # previous semester had no readable total
                            pending.append(entry)
                    previous = main_rows[-1]
                    continue
                for idx, codes in code_cells:
                    title = next((c for c in cells[idx + 1:] if c and not codes_in(c)), "")
                    for code in codes:
                        stacked = (previous is not None and not has_marks
                                   and slot_number(code) == slot_number(previous["code"])
                                   and not previous["code"].endswith("X"))
                        if stacked:
                            main_rows.append({**previous, "code": code, "title": title})
                        else:
                            listed.append({"code": code, "title": title, "page": page_no + 1})
    return {"source": source, "branch": branch, "main": main_rows,
            "listed": listed, "totals": totals}


def load_manual(sources):
    """Courses typed in by hand from scanned scheme pages (data/manual_courses.json)."""
    urls = {s["file"]: s["url"] for s in sources}
    results = []
    for doc in json.loads(MANUAL.read_text(encoding="utf-8")):
        main_rows, totals = [], []
        for semester in doc["semesters"]:
            parsed = 0
            for item in semester["courses"]:
                names, credits = item.split("=")
                parsed += int(credits)
                for code in names.split("/"):
                    code = code.upper()
                    main_rows.append({"code": code, "title": "", "credits": int(credits),
                                      "category": "", "page": 0,
                                      "semester": semester_of(code)})
            totals.append({"page": 0, "printed": semester["total"], "parsed": parsed,
                           "semester": main_rows[-1]["semester"]})
        electives = [{**main_rows[0], "code": code, "credits": group["credits"],
                      "semester": semester_of(code)}
                     for group in doc["electives"] for code in group["codes"]]
        results.append({"source": {"file": doc["file"], "url": urls[doc["file"]]},
                        "branch": doc["name"], "main": main_rows, "listed": [],
                        "electives": electives, "totals": totals})
    return results


def resolve(result):
    """Give every listed elective the credits of its slot row in the same PDF."""
    slots = defaultdict(list)
    for row in result["main"]:
        slots[slot_number(row["code"])].append(row)
    rows, unresolved = [], []
    for row in result["main"]:
        rows.append({**row, "is_slot": int(bool(re.search(r"X", row["code"]))), "is_elective": 0})
    rows += [{**e, "is_slot": 0, "is_elective": 1} for e in result.get("electives", [])]
    known = {r["code"] for r in rows}
    for item in result["listed"]:
        if item["code"] in known or "X" in item["code"][-1:]:
            continue
        number = slot_number(item["code"])
        match = slots.get(number)
        if not match and number and number.startswith("8"):
            # VIII semester online electives: options 801/802 fill slots 811x/812x
            match = slots.get(str(int(number) + 10))
        if not match:
            unresolved.append(item)
            continue
        slot = match[0]
        rows.append({**slot, "code": item["code"], "title": item["title"], "page": item["page"],
                     "is_slot": 0, "is_elective": 1})
        known.add(item["code"])
    return rows, unresolved


# From the 2022 B.E./B.Tech regulations (clauses 22OB6.1 - 22OB6.7)
GRADES = [(90, "O", 10), (80, "A+", 9), (70, "A", 8), (60, "B+", 7),
          (55, "B", 6), (50, "C", 5), (40, "P", 4), (0, "F", 0)]
RULES = {"degree_credits": 160, "min_cie": 20, "min_see": 18, "min_total": 40,
         "percentage_per_cgpa_point": 10}

SCHEMA = """
CREATE TABLE rules    (name TEXT PRIMARY KEY, value INT);
CREATE TABLE grades   (min_marks INT, letter TEXT, points INT);
CREATE TABLE programs (id INTEGER PRIMARY KEY, name TEXT, source_url TEXT);
CREATE TABLE courses  (program_id INT REFERENCES programs(id), code TEXT, title TEXT, semester INT,
                       credits INT, category TEXT, is_elective INT, is_slot INT, page INT);
CREATE INDEX idx_course ON courses (code);
-- one row per code: the most common credit value across programmes
CREATE TABLE course_lookup (code TEXT PRIMARY KEY, title TEXT, semester INT, credits INT,
                            conflicting INT);
"""


def main():
    sources = [s for s in json.loads(SOURCES.read_text(encoding="utf-8")) if s["scheme"] == 2022 and s["status"] == "ok" and not EXCLUDE.search(s["file"])]
    with cf.ProcessPoolExecutor() as pool:
        results = list(pool.map(parse_pdf, sources))
    manual = load_manual(sources)
    replaced = {m["source"]["file"] for m in manual}
    results = [r for r in results if r["source"]["file"] not in replaced] + manual

    DB.unlink(missing_ok=True)
    con = sqlite3.connect(DB)
    con.executescript(SCHEMA)
    con.executemany("INSERT INTO grades VALUES (?,?,?)", GRADES)
    con.executemany("INSERT INTO rules VALUES (?,?)", RULES.items())
    report = {"empty_files": [], "total_mismatches": [], "unresolved_electives": [], "conflicts": []}
    seen = defaultdict(list)
    for result in results:
        src = result["source"]
        rows, unresolved = resolve(result)
        if not rows:
            report["empty_files"].append(src["url"])
            continue
        name = NAMES.get(src["file"]) or result["branch"] or src["file"].split("__")[-1]
        pid = con.execute("INSERT INTO programs (name, source_url) VALUES (?,?)",
                          (name, src["url"])).lastrowid
        for r in rows:
            con.execute("INSERT INTO courses VALUES (?,?,?,?,?,?,?,?,?)",
                        (pid, r["code"], r["title"], r["semester"], r["credits"],
                         r["category"], r["is_elective"], r["is_slot"], r["page"]))
            if not r["is_slot"]:
                seen[r["code"]].append((r["credits"], r["title"], r["semester"], src["url"]))
        report["total_mismatches"] += [{"url": src["url"], **t} for t in result["totals"]
                                       if t["printed"] != t["parsed"]]
        report["unresolved_electives"] += [{"url": src["url"], **u} for u in unresolved]

    for code, values in sorted(seen.items()):
        counts = Counter(v[0] for v in values)
        credits = counts.most_common(1)[0][0]
        title = next((v[1] for v in values if v[0] == credits and v[1]), "")
        semester = next(v[2] for v in values if v[0] == credits)
        con.execute("INSERT INTO course_lookup VALUES (?,?,?,?,?)",
                    (code, title, semester, credits, int(len(counts) > 1)))
        if len(counts) > 1:
            report["conflicts"].append({"code": code, "credits": dict(counts),
                                        "urls": sorted({v[3] for v in values})})
    con.commit()

    report["totals_checked"] = sum(len(r["totals"]) for r in results)
    REPORT.write_text(json.dumps(report, indent=1), encoding="utf-8")
    print("documents:", con.execute("SELECT COUNT(*) FROM programs").fetchone()[0])
    print("course codes:", len(seen))
    print("totals checked:", report["totals_checked"])
    for key, value in report.items():
        if isinstance(value, list):
            print(f"{key}: {len(value)}")
    con.close()


if __name__ == "__main__":
    main()
