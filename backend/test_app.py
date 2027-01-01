"""Run with:  python test_app.py   (uses a made-up result sheet, no real student data)"""
import os
import tempfile
import time

import fitz
import jwt
from cryptography.hazmat.primitives.asymmetric import rsa

os.environ["USERS_DB"] = os.path.join(tempfile.mkdtemp(), "users.db")  # never the real one

import auth
import grading
import usn
import vision
from fastapi.testclient import TestClient

from main import app, evaluate

SHEET = [("BMATS101", 50, 43), ("BPHYS102", 50, 40), ("BPOPS103", 49, 32), ("BENGK106", 47, 36),
         ("BKBKK107", 47, 43), ("BIDTK158", 50, 42), ("BESCK104C", 50, 40), ("BETCK105H", 50, 38)]


def sheet():
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((40, 50), "University Seat Number : 1XX23CI001")  # made up
    page.insert_text((260, 80), "Semester : 1")
    for i, (code, internal, external) in enumerate(SHEET):
        y = 120 + 30 * i
        for x, text in ((40, code), (120, "SOME SUBJECT NAME"), (310, internal), (370, external),
                        (420, internal + external), (470, "P"), (500, "2024-03-05")):
            page.insert_text((x, y), str(text))
    return doc


KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
ISSUER = "https://test.clerk.example"


class Keys:  # stands in for Clerk's published signing keys
    def get_signing_key_from_jwt(self, token):
        return type("K", (), {"key": KEY.public_key()})


auth._clerk = lambda: (ISSUER, Keys())


def client(user="user_a", key=KEY, **claims):
    token = jwt.encode({"iss": ISSUER, "sub": user, "exp": time.time() + 600, **claims}, key, "RS256")
    return TestClient(app, headers={"Authorization": f"Bearer {token}"})


def upload(name, data, user="user_a"):
    client(user).delete("/api/me")
    return client(user).post("/api/results", files=[("files", (name, data))])


def check(name, data):
    response = upload(name, data)
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["warnings"] == [], body["warnings"]
    semester = body["semesters"][0]
    assert (semester["semester"], len(semester["courses"]), semester["credits"]) == (1, 8, 20), body
    assert semester["sgpa"] == body["cgpa"] == 9.65, body
    print("ok", name)


def fake_model(jpeg):
    assert jpeg[:2] == b"\xff\xd8"
    return {"usn": "1XX23CI001", "rows": [
        {"code": c, "internal": i, "external": e, "total": i + e, "result": "P", "semester": 1}
        for c, i, e in SHEET]}


if __name__ == "__main__":
    assert usn.read("1XX23CI001")["scheme"] == 2022
    assert usn.read("1XX25CS401")["scheme"] == 2022  # lateral entry
    assert usn.read("1XX25CS001")["scheme"] == 2025
    doc = sheet()
    vision.read = None  # a text PDF must never reach the model
    check("text.pdf", doc.tobytes())

    vision.read = fake_model  # no network or API key needed
    picture = doc[0].get_pixmap(dpi=100).tobytes("png")
    check("image.png", picture)
    scanned = fitz.open()
    scanned.new_page().insert_image(scanned[0].rect, stream=picture)
    check("scanned.pdf", scanned.tobytes())

    vision.read = lambda jpeg: {"rows": [{"code": "BMATS101", "internal": 50, "external": 43,
                                         "total": 99, "result": "P"}]}
    body = upload("x.png", picture).json()
    assert body["cgpa"] is None and len(body["warnings"]) == 1, body
    print("ok marks that do not add up are refused")

    rows = [{"code": "BMATS101", "internal": 30, "external": e, "total": 30 + e,
             "result": "P" if e >= 18 else "F", "semester": 1} for e in (9, 40)]
    for order in (rows, rows[::-1]):
        course = evaluate(grading.connect(), order)["semesters"][0]["courses"][0]
        assert (course["total"], course["grade"], course["improved_from"]) == (70, "A", 39), course
    print("ok the better attempt counts in any order")

    rv = fitz.open()
    page = rv.new_page(width=700)
    page.insert_text((260, 80), "Semester : 1")
    for x, text in zip((360, 500), ("Old", "RV")):
        page.insert_text((x, 100), text)
    # internal, old, result, RV, result, final, result: one mark went up, one went down
    for i, values in enumerate((("BMATS101", 50, 39, "P", 48, "P", 48, "P"),
                                ("BPHYS102", 44, 30, "P", 20, "P", 20, "P"))):
        for x, value in zip((40, 300, 360, 420, 480, 540, 600, 660), values):
            page.insert_text((x, 130 + 24 * i), str(value))
    body = upload("rv.pdf", rv.tobytes()).json()
    got = {c["code"]: (c["total"], c["improved_from"]) for c in body["semesters"][0]["courses"]}
    assert got == {"BMATS101": (98, 89), "BPHYS102": (74, 64)}, body
    assert len(body["warnings"]) == 1, body
    print("ok revaluation sheet counts the greater marks")

    # one file, three semesters: two headings on a page, then a table running over the page
    joined = fitz.open()

    def lines(page, y, codes):
        for code in codes:
            for x, text in ((40, code), (310, 45), (370, 40), (420, 85), (470, "P")):
                page.insert_text((x, y), str(text))
            y += 20

    page = joined.new_page()
    page.insert_text((260, 300), "Semester : 2")  # written first, printed lower
    lines(page, 320, ["BMATS201"])
    page.insert_text((260, 80), "Semester : 1")
    lines(page, 110, ["BMATS101", "BPHYS102"])
    page = joined.new_page()
    page.insert_text((260, 80), "Semester : 3")
    lines(page, 110, ["BCS301"])
    lines(joined.new_page(), 60, ["BBOC407"])  # no heading: still semester 3
    for _ in range(5):
        joined.new_page()
    body = upload("joined.pdf", joined.tobytes()).json()
    got = {s["semester"]: sorted(c["code"] for c in s["courses"]) for s in body["semesters"]}
    assert got == {1: ["BMATS101", "BPHYS102"], 2: ["BMATS201"], 3: ["BBOC407", "BCS301"]}, body
    for number, who in enumerate(("1XX23CI001", "1XX23CI002")):
        joined[number].insert_text((40, 40), f"University Seat Number : {who}")
    mixed = upload("mixed.pdf", joined.tobytes())
    assert mixed.status_code == 422 and "more than one USN" in mixed.text, mixed.text
    print("ok a file with several semesters is split, and two USNs are refused")

    # a grade card has letter grades only; a marks sheet of the same grade is preferred
    codes = [c for c, _, _ in SHEET]
    vision.read = lambda jpeg: {"usn": "1XX23CI001", "rows": [
        {"code": c, "grade": g, "points": p, "semester": 1}
        for c, g, p in zip(codes, ["O", "O", "A+", "A+", "O", "O", "O", "A+"],
                           [10, 10, 9, 9, 10, 10, 10, 9])] + [{"code": "BCS301", "grade": "O", "points": 4}]}
    response = upload("card.png", picture)
    body = response.json()
    assert response.status_code == 200 and len(body["warnings"]) == 1, response.text  # BCS301 disagrees
    assert [c["total"] for c in body["semesters"][0]["courses"]] == [None] * 8, body
    assert client().get("/api/card").status_code == 200
    body = client().post("/api/results", files=[("files", ("t.pdf", doc.tobytes()))]).json()
    assert body["cgpa"] == 9.65 and all(c["total"] for c in body["semesters"][0]["courses"]), body
    print("ok grade cards are read, and marks take their place")

    anonymous = TestClient(app)
    assert anonymous.get("/api/me").status_code == 401
    forged = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    assert client(key=forged).get("/api/me").status_code == 401
    assert client(exp=time.time() - 60).get("/api/me").status_code == 401
    assert client(azp="https://elsewhere.example").get("/api/me").status_code == 401
    print("ok only valid sign-in tokens are accepted")

    assert upload("text.pdf", doc.tobytes()).status_code == 200
    me = client()
    me.post("/api/results", files=[("files", ("again.pdf", doc.tobytes()))])
    body = me.get("/api/me").json()
    assert body["cgpa"] == 9.65 and len(body["semesters"][0]["courses"]) == 8, body
    assert client("user_b").get("/api/me").json()["semesters"] == []
    print("ok marks are saved once, for their owner only")

    body = me.put("/api/courses/BMATS101", json={"internal": 20, "external": 10, "result": "F"}).json()
    course = next(c for c in body["semesters"][0]["courses"] if c["code"] == "BMATS101")
    assert (course["total"], course["grade"], course["edited"]) == (30, "F", True), course
    assert me.put("/api/courses/BMATS101", json={"internal": 60, "external": 60, "result": "P"}).status_code == 422
    assert client("user_b").put("/api/courses/BMATS101", json={"internal": 1, "external": 1, "result": "P"}).status_code == 404
    assert me.delete("/api/courses/BMATS101/edit").json()["cgpa"] == 9.65
    print("ok marks can be edited and restored")

    assert me.delete("/api/semesters/1").json()["semesters"] == []
    assert me.delete("/api/me").json()["student"] is None
    print("ok semesters and accounts can be cleared")

    me.post("/api/results", files=[("files", ("a.pdf", doc.tobytes()))])
    me.put("/api/courses/BMATS101", json={"internal": 45, "external": 45, "result": "P"})
    pdf = me.get("/api/card", params={"semesters": 1})
    assert pdf.headers["content-type"] == "application/pdf", pdf.text
    made = fitz.open(stream=pdf.content, filetype="pdf")
    text = "".join(page.get_text() for page in made)
    assert made.page_count >= 2 and "SGPA card, semester 1" in text and "not issued by VTU" in text, text
    assert "9.65" in text and "90*" in text and "typed in by the student" in text, text
    first = made[0].get_text()
    assert "Internal" in first and "External" in first and "BPHYS102" in first, first
    assert me.get("/api/card", params={"semesters": 5}).status_code == 404
    assert client("user_b").get("/api/card").status_code == 404
    assert anonymous.get("/api/card").status_code == 401
    me.delete("/api/me")
    print("ok the card shows its working and says it is unofficial")

    form = {"name": " Asha ", "usn": "1xx23ci001", "college": "Example College", "semester": 3}
    fresh = client("user_p")
    saved = fresh.put("/api/profile", json=form).json()
    assert (saved["name"], saved["usn"], saved["usn_locked"]) == ("Asha", "1XX23CI001", False), saved
    assert saved["branch"].startswith("Computer Science"), saved
    assert fresh.put("/api/profile", json={**form, "usn": "nonsense"}).status_code == 422
    assert fresh.put("/api/profile", json={**form, "name": "  "}).status_code == 422
    assert fresh.put("/api/profile", json={**form, "phone": "+91 9876543210"}).status_code == 200
    assert fresh.put("/api/profile", json={**form, "phone": "call me"}).status_code == 422
    assert "phone" in fresh.put("/api/profile", json={**form, "phone": "+919876543210"}).json()["detail"]
    assert any(c["code"] == "1CR" for c in fresh.get("/api/colleges").json())
    moved = fresh.put("/api/profile", json={**form, "usn": "1XX23EC001", "branch": saved["branch"]}).json()
    assert moved["branch"].startswith("Electronics"), moved
    fresh.put("/api/profile", json=form)
    assert client("user_q").get("/api/profile").json()["usn"] == ""
    fresh.post("/api/results", files=[("files", ("a.pdf", doc.tobytes()))])
    assert fresh.put("/api/profile", json={**form, "usn": "1XX23CI002"}).status_code == 422
    assert fresh.get("/api/me").json()["name"] == "Asha"
    fresh.delete("/api/me")
    assert "name" not in fresh.get("/api/profile").json()
    print("ok profile is saved per student and keeps the USN with its marks")

    bad = client().post("/api/results", files=[("files", ("x.txt", b"hello"))])
    assert bad.status_code == 422
    print("ok rejects other files")
