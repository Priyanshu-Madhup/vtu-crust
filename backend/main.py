import json
from pathlib import Path
from typing import Literal

import uvicorn
from fastapi import Depends, FastAPI, File, HTTPException, Query, Response, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field

import auth
import card
import grading
import results
import store
import usn
import vision

MAX_FILES = 10
MAX_BYTES = 20 * 1024 * 1024
# built by scripts/fetch_colleges.py
COLLEGES = json.loads((Path(__file__).resolve().parent / "data" / "colleges.json")
                      .read_text(encoding="utf-8"))["colleges"]

# no public API pages: they describe how the app is built
app = FastAPI(title="VTU Crust API", docs_url=None, redoc_url=None, openapi_url=None)

app.add_middleware(
    CORSMiddleware,
    allow_origins=auth.ORIGINS,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(RequestValidationError)
def invalid(request, error):
    # the app shows "detail" as it is, so say which field is wrong
    field = str(error.errors()[0]["loc"][-1])
    return JSONResponse({"detail": f"Check the {field} field and try again."}, status_code=422)


@app.get("/")
def root():
    return {"message": "VTU Crust API is running"}


@app.get("/api/branches")
def branches():
    rows = grading.connect().execute(
        "SELECT DISTINCT name FROM programs WHERE name NOT LIKE 'First year%' ORDER BY name")
    return [name for (name,) in rows]


@app.get("/api/colleges")
def colleges():
    return COLLEGES


def evaluate(con, rows, branch=None, edits=None):
    """SGPA per semester and CGPA from parsed rows.

    A subject can appear more than once (revaluation, makeup). The best attempt counts,
    a pass before a fail and then the higher total, whatever the upload order.
    """
    attempts, warnings = {}, []
    for row in rows:
        code = row["code"]
        if row.get("unreadable"):
            warnings.append(f"{code}: marks could not be read reliably, so it is not counted.")
            continue
        if row["result"] == "W":
            warnings.append(f"{code}: result is withheld, so it is not counted.")
            continue
        credits, branch_dependent = grading.course(con, code, branch)
        if credits is None:
            warnings.append(f"{code}: not in the 2022 scheme database, so it is not counted.")
            continue
        if branch_dependent:
            warnings.append(f"{code}: credits depend on your branch. Select it to be sure.")
        if row["total"] is None:  # from a grade card
            letter, points = grading.letter_for(con, row["points"]), row["points"]
        else:
            letter, points = grading.letter_and_points(con, row["total"], row["result"])
        attempts.setdefault(code, []).append(
            {**row, "title": grading.title(con, code), "credits": credits,
             "grade": letter, "points": points})

    courses = []
    for tries in attempts.values():
        # with the same grade, a sheet with marks says more than a grade card
        best = max(tries, key=lambda c: (c["result"] == "P", c["points"], c["total"] is not None,
                                         c["total"] or 0))
        marked = [c["total"] for c in tries if c["total"] is not None]
        edit = (edits or {}).get(best["code"])
        if edit:
            total = edit["internal"] + edit["external"]
            letter, points = grading.letter_and_points(con, total, edit["result"])
            courses.append({**best, **edit, "total": total, "grade": letter, "points": points,
                            "improved_from": None, "edited": True})
        else:
            courses.append({**best, "improved_from": min(marked) if best["total"] is not None and min(marked) < best["total"] else None,
                            "edited": False})
    semesters = []
    for number in sorted({c["semester"] for c in courses}):
        subset = [c for c in courses if c["semester"] == number]
        semesters.append({"semester": number, "sgpa": grading.average(subset),
                          "credits": sum(c["credits"] for c in subset), "courses": subset})
    for semester in semesters:
        if all(a.get("reval") for c in semester["courses"] for a in attempts[c["code"]]):
            warnings.append(f"Semester {semester['semester']}: only revaluation subjects are here. "
                            "Add the semester's result sheet too.")
    cgpa = grading.average(courses)
    return {"semesters": semesters, "cgpa": cgpa,
            "percentage": None if cgpa is None else round(cgpa * 10, 1),
            "warnings": warnings}


def dashboard(con, user, warnings=()):
    """Everything the signed-in student sees, worked out from what is saved."""
    profile = store.profile(con, user)
    student = usn.read(profile["usn"])
    branch = profile["branch"] or (student and student["branch"])
    result = evaluate(grading.connect(), store.attempts(con, user), branch, store.edits(con, user))
    result["warnings"] = list(warnings) + result["warnings"]
    name = store.details(con, user).get("name")
    return {"student": student, "branch": branch, "name": name, **result}


@app.get("/api/me")
def me(user: str = Depends(auth.user_id)):
    with store.connect() as con:
        return dashboard(con, user)


@app.post("/api/results")
def upload(files: list[UploadFile] = File(...), user: str = Depends(auth.user_id)):
    """Marks are saved; the files are not. Photos and scans are sent to OpenRouter."""
    if len(files) > MAX_FILES:
        raise HTTPException(413, f"Upload at most {MAX_FILES} files.")
    rows, students = [], {}
    for file in files:
        data = file.file.read(MAX_BYTES + 1)
        if len(data) > MAX_BYTES:
            raise HTTPException(413, f"{file.filename}: file is larger than 20 MB.")
        try:
            found, student = results.parse(data)
        except results.UnreadableFile as exc:
            raise HTTPException(422, f"{file.filename}: {exc}") from exc
        except vision.VisionError as exc:
            raise HTTPException(502, f"{file.filename}: {exc}") from exc
        if student:
            if student["scheme"] != 2022:
                raise HTTPException(422, f"{file.filename}: this USN follows the {student['scheme']} "
                                         "scheme. Only the 2022 scheme is supported.")
            students[student["usn"]] = student
        if not found:
            raise HTTPException(422, f"{file.filename}: no VTU subject rows found.")
        rows += found

    with store.connect() as con:
        profile = store.profile(con, user)
        if profile["usn"]:
            students.setdefault(profile["usn"], None)
        if len(students) > 1:
            raise HTTPException(422, "These results belong to a different USN from the one saved. "
                                     "Check the USN in your profile.")
        store.save_profile(con, user, next(iter(students), None), profile["branch"])
        store.add_attempts(con, user, [r for r in rows if not r.get("unreadable")])
        unreadable = [f"{r['code']}: marks could not be read reliably, so it is not saved."
                      for r in rows if r.get("unreadable")]
        return dashboard(con, user, unreadable)


class Marks(BaseModel):
    internal: int = Field(ge=0, le=100)
    external: int = Field(ge=0, le=100)
    result: Literal["P", "F", "A"]


@app.put("/api/courses/{code}")
def edit_course(code: str, marks: Marks, user: str = Depends(auth.user_id)):
    if marks.internal + marks.external > 100:
        raise HTTPException(422, "Internal and external marks cannot add up to more than 100.")
    with store.connect() as con:
        if code not in {a["code"] for a in store.attempts(con, user)}:
            raise HTTPException(404, "That subject is not in your results.")
        store.save_edit(con, user, code, marks.internal, marks.external, marks.result)
        return dashboard(con, user)


@app.delete("/api/courses/{code}/edit")
def undo_edit(code: str, user: str = Depends(auth.user_id)):
    with store.connect() as con:
        store.delete_edit(con, user, code)
        return dashboard(con, user)


class Branch(BaseModel):
    branch: str = Field(max_length=120)


@app.put("/api/branch")
def set_branch(body: Branch, user: str = Depends(auth.user_id)):
    with store.connect() as con:
        store.save_profile(con, user, store.profile(con, user)["usn"], body.branch or None)
        return dashboard(con, user)


class Details(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    name: str = Field(min_length=1, max_length=80)
    usn: str = Field(min_length=1, max_length=10)
    college: str = Field(min_length=1, max_length=120)
    branch: str = Field("", max_length=120)
    semester: int = Field(ge=1, le=8)
    section: str = Field("", max_length=5)
    # "+91 9876543210": country code, space, number
    phone: str = Field("", max_length=22, pattern=r"^((\+[0-9]{1,4} )?[0-9 ]{6,15})?$")
    linkedin: str = Field("", max_length=200)
    github: str = Field("", max_length=200)
    about: str = Field("", max_length=300)


def profile_view(con, user):
    saved = store.profile(con, user)
    student = usn.read(saved["usn"])
    return {**store.details(con, user), "usn": saved["usn"] or "",
            "branch": saved["branch"] or (student and student["branch"]) or "",
            # once marks are saved they belong to this USN
            "usn_locked": bool(saved["usn"] and store.attempts(con, user))}


@app.get("/api/profile")
def read_profile(user: str = Depends(auth.user_id)):
    with store.connect() as con:
        return profile_view(con, user)


@app.put("/api/profile")
def save_profile(body: Details, user: str = Depends(auth.user_id)):
    student = usn.read(body.usn)
    if not student:
        raise HTTPException(422, "That USN does not look right. It is like 1XX23CI001.")
    if student["scheme"] != 2022:
        raise HTTPException(422, f"This USN follows the {student['scheme']} scheme. "
                                 "Only the 2022 scheme is supported.")
    if not (student["branch"] or body.branch):
        raise HTTPException(422, "Select your branch.")
    with store.connect() as con:
        current = profile_view(con, user)
        if current["usn_locked"] and student["usn"] != current["usn"]:
            raise HTTPException(422, "Your saved results belong to another USN. "
                                     "Delete your data first to switch.")
        # only keep a branch the USN does not already say
        # a branch left over from the previous USN is not a choice either
        stale = student["branch"] and student["usn"] != current["usn"] and body.branch == current["branch"]
        branch = None if stale or body.branch == student["branch"] else body.branch or None
        store.save_profile(con, user, student["usn"], branch)
        store.save_details(con, user, body.model_dump(exclude={"usn", "branch"}))
        return profile_view(con, user)


@app.get("/api/card")
def download_card(semesters: list[int] = Query(default=[]), user: str = Depends(auth.user_id)):
    """The chosen semesters (all by default) as a PDF with the calculation."""
    with store.connect() as con:
        shown = dashboard(con, user)
        details = store.details(con, user)
    chosen = [s for s in shown["semesters"] if not semesters or s["semester"] in semesters]
    if not chosen or set(semesters) - {s["semester"] for s in chosen}:
        raise HTTPException(404, "There are no results for those semesters.")
    student = {**details, "usn": (shown["student"] or {}).get("usn"), "branch": shown["branch"]}
    return Response(card.build(student, chosen), media_type="application/pdf")


@app.delete("/api/semesters/{number}")
def remove_semester(number: int, user: str = Depends(auth.user_id)):
    with store.connect() as con:
        store.delete_semester(con, user, number)
        return dashboard(con, user)


@app.delete("/api/me")
def erase(user: str = Depends(auth.user_id)):
    with store.connect() as con:
        store.delete_user(con, user)
        return dashboard(con, user)


if __name__ == "__main__":
    here = str(Path(__file__).resolve().parent)
    uvicorn.run("main:app", port=8000, reload=True, server_header=False, app_dir=here, reload_dirs=[here])
