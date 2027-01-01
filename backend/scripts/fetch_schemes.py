"""Download the official VTU B.E./B.Tech 2022 scheme PDFs.

Usage:  python fetch_schemes.py        -> backend/.cache/pdfs + backend/data/sources.json
"""
import concurrent.futures as cf
import html
import json
import re
import urllib.request
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
PDF_DIR = BACKEND / ".cache" / "pdfs"
SOURCES = BACKEND / "data" / "sources.json"
SITE = "https://vtu.ac.in/"
INDEX = SITE + "b-e-scheme-syllabus/"


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    return urllib.request.urlopen(req, timeout=180).read()


def is_scheme_doc(url):
    folder, name = url[len(SITE):].rsplit("/", 1)
    return folder in ("pdf/2022_3to8", "pdf/2022syll") and bool(re.search(
        r"(sch|scheme|aeroch|scyll|^\d\d.*ch)[^/]*\.pdf$", name.lower()))


def download(item):
    url = item["url"]
    target = PDF_DIR / item["file"]
    if not (target.exists() and target.stat().st_size > 1000):
        try:
            data = fetch(url)
        except Exception as exc:
            return {**item, "status": str(exc)}
        if data[:4] != b"%PDF":
            return {**item, "status": "not a pdf"}
        target.write_bytes(data)
    return {**item, "status": "ok"}


def main():
    PDF_DIR.mkdir(parents=True, exist_ok=True)
    SOURCES.parent.mkdir(parents=True, exist_ok=True)
    page = fetch(INDEX).decode("utf-8", "replace")
    items = {}
    for href in re.findall(r'href="([^"]+\.pdf)"', page, re.I):
        url = html.unescape(href).replace("http://", "https://")
        if url.startswith("/"):
            url = SITE + url[1:]
        if url.startswith(SITE) and is_scheme_doc(url):
            name = url[len(SITE):].replace("/", "__")
            items[url] = {"url": url, "file": name, "scheme": 2022}
    with cf.ThreadPoolExecutor(6) as pool:
        results = list(pool.map(download, items.values()))
    SOURCES.write_text(json.dumps(results, indent=1), encoding="utf-8")
    failed = [r for r in results if r["status"] != "ok"]
    print(f"{len(results) - len(failed)}/{len(results)} downloaded")
    for r in failed:
        print("  FAILED", r["url"], r["status"])


if __name__ == "__main__":
    main()
