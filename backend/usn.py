"""What a VTU University Seat Number says, e.g. 1XX23CI001.

1 | CR college | 23 year of admission | CI branch | 039 serial (400+ = lateral entry)
"""
import re

PATTERN = re.compile(r"\b[1-4][A-Z]{2}(\d{2})([A-Z]{2})(\d{3})\b")

# Codes from https://vtu.ac.in/pdf/UG2024/stream.pdf -> branch names used in vtu.db
BRANCHES = {
    "CV": "Civil Engineering", "MI": "Mining Engineering",
    "CS": "Computer Science and Engineering", "CE": "Computer Engineering",
    "AD": "Artificial Intelligence & Data Science", "AI": "Artificial Intelligence and Machine Learning",
    "BT": "Biotechnology", "CM": "Computer and Communication Engineering",
    "CB": "Computer Science and Business System", "CG": "Computer Science and Design",
    "CO": "Computer Science and Engineering(IoT)",
    "CI": "Computer Science & Engineering(Artificial Intelligence & Machine Learning)",
    "CA": "CSE (Artificial Intelligence)", "CY": "CSE (Cyber Security)", "CD": "CSE (Data Science)",
    "IC": "Computer Science and Engineering(IoT & Cyber Security including Blockchain)",
    "DS": "Data Science", "IS": "Information Science and Engineering", "CR": "Computer Science",
    "EC": "Electronics and Communication Engineering", "BM": "Biomedical Engineering",
    "EE": "Electrical & Electronics Engineering", "EI": "Electronics and Instrumentation Engineering",
    "ET": "Electronics and Telecommunication Engineering", "IO": "Industrial Internet of Things",
    "VL": "Electronics Engineering (VLSI Design and Technology)",
    "EA": "Electronics and Communication (Advanced Communication Technology)",
    "UE": "Electronics and Computer Engineering",
    "AE": "Aeronautical Engineering", "AS": "Aerospace Engineering", "AG": "Agricultural Engineering",
    "AU": "Automobile Engineering", "CH": "Chemical Engineering",
    "IP": "Industrial and Production Engineering", "IM": "Industrial Engineering and Management",
    "MR": "Marine Engineering", "MM": "Mechanical and Smart Manufacturing",
    "ME": "Mechanical Engineering", "MT": "Mechatronics Engineering",
    "RA": "Robotics & Automation", "RI": "Robotics & Artificial Intelligence",
    "ST": "Silk Technology", "TX": "Textile Technology", "SA": "Smart Agritech",
}


def read(usn):
    """Details of a USN, or None if it does not look like one."""
    match = PATTERN.fullmatch((usn or "").strip().upper())
    if not match:
        return None
    year, code, serial = 2000 + int(match[1]), match[2], int(match[3])
    lateral = serial >= 400
    # lateral entrants join third semester, so they follow the batch one year ahead of them
    batch = year - 1 if lateral else year
    scheme = 2025 if batch >= 2025 else 2022 if batch >= 2022 else 2021 if batch == 2021 else 2018
    return {"usn": match[0], "year": year, "branch_code": code, "branch": BRANCHES.get(code),
            "lateral_entry": lateral, "scheme": scheme}
