from pathlib import Path
from typing import Literal

import uvicorn
from fastapi import Depends, FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

import auth
import grading
import results
import store
import usn
import vision

MAX_FILES = 10
MAX_BYTES = 10 * 1024 * 1024

app = FastAPI(title="VTU Crust API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=auth.ORIGINS,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
def root():
    return {"message": "VTU Crust API is running"}


@app.get("/api/branches")
def branches():
    rows = grading.connect().execute(
        "SELECT DISTINCT name FROM programs WHERE name NOT LIKE 'First year%' ORDER BY name")
    return [name for (name,) in rows]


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
        letter, points = grading.letter_and_points(con, row["total"], row["result"])
        attempts.setdefault(code, []).append(
            {**row, "title": grading.title(con, code), "credits": credits,
             "grade": letter, "points": points})

    courses = []
    for tries in attempts.values():
        best = max(tries, key=lambda c: (c["result"] == "P", c["total"]))
        lowest = min(c["total"] for c in tries)
        edit = (edits or {}).get(best["code"])
        if edit:
            total = edit["internal"] + edit["external"]
            letter, points = grading.letter_and_points(con, total, edit["result"])
            courses.append({**best, **edit, "total": total, "grade": letter, "points": points,
                            "improved_from": None, "edited": True})
        else:
            courses.append({**best, "improved_from": lowest if lowest < best["total"] else None,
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
    return {"student": student, "branch": branch, **result}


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
            raise HTTPException(413, f"{file.filename}: file is larger than 10 MB.")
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
            raise HTTPException(422, "These results belong to a different USN from the ones saved. "
                                     "Delete your data first to switch.")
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
    uvicorn.run("main:app", port=8000, reload=True, app_dir=here, reload_dirs=[here])
