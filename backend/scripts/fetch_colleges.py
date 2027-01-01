"""Build data/colleges.json from VTU's own college pages.

Names and districts come from the current region and autonomous lists. USN college codes come
from VTU's older "affiliated institute" page and are matched to those names.
That page predates autonomy, so codes of autonomous colleges come from public college code
lists (EXTRA below).
Run: python scripts/fetch_colleges.py
"""
import html
import json
import re
from difflib import SequenceMatcher
from pathlib import Path

import httpx

OUT = Path(__file__).resolve().parent.parent / "data" / "colleges.json"
SITE = "https://vtu.ac.in/"
# page -> first digit of the USN in that region (autonomous colleges are spread over all four)
PAGES = {"bengaluru-affiliated-colleges": "1", "belagavi-affiliated-colleges": "2",
         "kalburagi-affilated-colleges": "3", "mysuru-affiliated-colleges": "4",
         "autonomous-colleges": None}
REGIONS = {"BENGALURU": "1", "BANGALORE": "1", "BELAGAVI": "2", "BELGAUM": "2",
           "KALABURAGI": "3", "KALBURGI": "3", "GULBARGA": "3", "MYSURU": "4", "MYSORE": "4"}
SMALL = {"of", "and", "for", "the"}
ACRONYMS = {"ACS", "AGM", "AMC", "APS", "ATME", "BGS", "BLDEA'S", "BMS", "BNM", "CMR", "GM", "GSSS",
            "HKBK", "HMS", "JSS", "KCT", "KLE", "KLS", "KNS", "KS", "KVG", "MVJ", "NIE", "PA", "PDA",
            "PES", "RL", "RNS", "RR", "RTE", "RV", "SEA", "SECAB", "SG", "SJB", "SJC", "SJM", "SKSVMA",
            "SLN", "SDM", "STJ", "UBDT", "VSM'S", "VTU", "EPCET", "NMAM", "NRV", "MS"}


# code -> words found in that college's name on the current lists
EXTRA = {
    "1BM": "BMS COLLEGE ENGINEERING", "1BY": "BMS INSTITUTE TECHNOLOGY", "1BN": "BNM INSTITUTE",
    "1DA": "AMBEDKAR INSTITUTE", "1DS": "DAYANANDA SAGAR COLLEGE ENGINEERING", "1GA": "GLOBAL ACADEMY",
    "1MJ": "MVJ COLLEGE", "1MS": "RAMAIAH INSTITUTE TECHNOLOGY", "1NC": "NAGARJUNA COLLEGE",
    "1NH": "NEW HORIZON COLLEGE", "1NT": "NITTE MEENAKSHI", "1RV": "R V COLLEGE ENGINEERING",
    "1SI": "SIDDAGANGA INSTITUTE", "2BA": "BASAVESHWARA ENGINEERING", "2GI": "GOGTE INSTITUTE",
    "2SD": "SDM COLLEGE ENGINEERING", "3PD": "D A COLLEGE ENGINEERING", "4AL": "ALVA INSTITUTE",
    "4BD": "BAPUJI INSTITUTE", "4CB": "CANARA ENGINEERING", "4MC": "MALNAD COLLEGE",
    "4MT": "MANGALORE INSTITUTE TECHNOLOGY", "4NI": "NATIONAL INSTITUTE ENGINEERING",
    "4PS": "P E S COLLEGE ENGINEERING", "4SF": "SAHYADRI COLLEGE", "4SO": "JOSEPH ENGINEERING",
    "4VV": "VIDYAVARDHAKA COLLEGE",
}


def text(value):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", value))).strip()


def get(page):
    response = httpx.get(SITE + page, follow_redirects=True, timeout=60)
    response.raise_for_status()
    return re.sub(r"<script.*?</script>|<style.*?</style>", " ", response.text, flags=re.S)


def nice(name):
    """ALL CAPS from the site -> readable, keeping initials."""
    def word(match):
        raw = match[0]
        if raw.replace(".", "") in ACRONYMS or "." in raw.rstrip("."):
            return raw
        lower = raw.lower()
        return lower if lower in SMALL else lower.capitalize()
    result = re.sub(r"[A-Z][A-Z'.]*", word, name.upper().replace("’", "'").strip(" ,."))
    return result[:1].upper() + result[1:]


def key(name):
    """A name with spelling differences between the two sources ironed out."""
    name = name.upper().replace("’", "'").replace("&", " AND ").replace("'S", "")
    name = re.sub(r"[.'’]", "", name)
    swaps = {"ENGG": "ENGINEERING", "ENGINERING": "ENGINEERING", "INST": "INSTITUTE", "TECH": "TECHNOLOGY",
             "TECHONOLOGY": "TECHNOLOGY", "GOVT": "GOVERNMENT", "MGMT": "MANAGEMENT",
             "MANGEMENT": "MANAGEMENT", "ACHARAYA": "ACHARYA", "ACHARYS": "ACHARYA"}
    words = [swaps.get(w, w) for w in re.findall(r"[A-Z0-9]+", name)]
    towns = {"BENGALURU", "BANGALORE", "BANGALURU", "MYSORE", "BELAGAVI", "MYSURU", "MANGALURU", "MANGALORE", "MOODABIDRI", "DAVANAGERE", "HASSAN", "SHIVAMOGGA", "MANDYA", "KUNDAPURA", "SULLIA"}
    return " ".join(w for w in words if w not in SMALL and w not in towns)


def codes():
    """[(region digit, two-letter code, name)] from the older page."""
    page = text(get("affiliated-institute"))
    region, found = "1", []
    for before, code, name in re.findall(
            r"(.{0,60}?)Code: ?([A-Z]{2}) College: ?(.*?)(?= STD Code| Rural/Urban| \d+ Code:|$)", page):
        header = re.search(r"\b(%s) 1 $" % "|".join(REGIONS), before.upper())
        if header:
            region = REGIONS[header[1]]
        # a region heading can end up on the tail of the previous college's name
        heading = re.search(r" (%s)$" % "|".join(REGIONS), name.strip())
        found.append((region, code, name.strip()[:heading.start()] if heading else name.strip()))
        if heading and name.strip().endswith(heading[1]) and heading[1].isupper():
            region = REGIONS[heading[1]]
    return found


def colleges():
    listed = {}
    for page, region in PAGES.items():
        for row in re.findall(r"<tr.*?</tr>", get(page), re.S):
            cells = [text(c) for c in re.findall(r"<t[dh].*?</t[dh]>", row, re.S)]
            if len(cells) < 3 or not cells[0].rstrip(".").isdigit():
                continue
            listed.setdefault(key(cells[1]), {"name": nice(cells[1]), "district": nice(cells[2]),
                                               "region": region, "code": None})
    known = codes()
    # best matches first, so a close name cannot take another college's code
    pairs = sorted(((SequenceMatcher(None, k, key(name)).ratio(), k, r, r + code)
                    for k, college in listed.items() for r, code, name in known
                    if college["region"] in (None, r)), reverse=True)
    used = set()
    for code, words in EXTRA.items():
        matches = [k for k in listed if all(w in k.split() for w in words.split())]
        if len(matches) == 1:
            listed[matches[0]]["code"] = code
            used.add(code)
        else:
            print(code, "matched", len(matches), matches)
    for score, k, _, code in pairs:
        if score >= 0.88 and not listed[k]["code"] and code not in used:
            listed[k]["code"] = code
            used.add(code)
    return sorted(({"name": c["name"], "district": c["district"], "code": c["code"]}
                   for c in listed.values()), key=lambda c: c["name"])


if __name__ == "__main__":
    result = colleges()
    assert len(result) > 150, f"only {len(result)} colleges found; has the site changed?"
    OUT.write_text(json.dumps({"source": SITE, "colleges": result}, indent=1), encoding="utf-8")
    print(len(result), "colleges,", sum(bool(c["code"]) for c in result), "with a USN code")
