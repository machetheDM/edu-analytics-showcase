"""
SASAMS CSV Results Importer
============================
Parses the 'Results per Grade/Subject' CSV exported from SASAMS and returns
a list of row dicts ready to be stored as TermResult records.

CSV structure (from Mahlontebe SASAMS export):
  Lines 1–10 : School metadata header
  Line 9      : "Year: 2026, Term: 1 - 2026/01/14 - 2026/03/27, ..."
  Then for each grade:
    header row  : " Grade 8,,, Number of learners..."
    column row  : " Subject,,% Average Mark,Level 1,...Level 7,,,,,"
    sub-header  : ",,,0 - 29.99,..."
    data rows   : " Creative Arts (Gr 08),,75.80,1,,,,74,69,114,,,,,258"
    blank row

Column indices (0-based):
  0  – Subject name with grade suffix "(Gr 08)"
  2  – % Average Mark
  3  – Level 1 count (0–29.99)
  4  – Level 2 count (30–39.99)
  5  – Level 3 count (40–49.99)
  6  – Level 4 count (50–59.99)
  7  – Level 5 count (60–69.99)
  8  – Level 6 count (70–79.99)
  9  – Level 7 count (80–100)
  13 – Absent / Non-complete count (may be empty)
  14 – Total learners
"""
from __future__ import annotations

import csv
import re
from pathlib import Path

# ── Subject name → code mapping ───────────────────────────────────────────────
_NAME_TO_CODE: dict[str, str] = {
    "agricultural sciences":               "AGRS",
    "creative arts":                       "CA",
    "economic management sciences":        "EMS",
    "english first additional language":   "ENGFA",
    "english home language":               "ENGHL",
    "geography":                           "GEOG",
    "history":                             "HIST",
    "life orientation":                    "LO",
    "life sciences":                       "LFSC",
    "mathematical literacy":               "MLIT",
    "mathematics":                         "MATH",
    "natural sciences":                    "NS",
    "physical sciences":                   "PHSC",
    "sepedi home language":                "SEPHL",
    "social sciences":                     "SS",
    "technology":                          "TECH",
    "tourism":                             "TRSM",
}

_GRADE_SECTION_RE = re.compile(r"grade\s+(\d+)", re.IGNORECASE)
_YEAR_TERM_RE     = re.compile(
    r"year\s*:\s*(\d{4}),\s*term\s*:\s*(\d+)", re.IGNORECASE)
_GRADE_SUFFIX_RE  = re.compile(r"\(gr\s*0*(\d+)\)", re.IGNORECASE)


def _int(val: str) -> int:
    try:
        return int(str(val).strip()) if str(val).strip() else 0
    except ValueError:
        return 0


def _float(val: str) -> float:
    try:
        return float(str(val).strip()) if str(val).strip() else 0.0
    except ValueError:
        return 0.0


def parse_sasams_csv(csv_path: str | Path) -> tuple[int, int, list[dict]]:
    """
    Parse a SASAMS 'Results per Grade/Subject' CSV file.

    Returns
    -------
    (year, term, rows)

    Where each row dict has keys:
        year, term, grade, subject, avg_mark,
        l1, l2, l3, l4, l5, l6, l7,
        absent_incomplete, total_learners
    """
    csv_path = Path(csv_path)
    year = term = 0
    rows: list[dict] = []
    current_grade: int | None = None
    skip_next: int = 0   # header lines to skip after grade section header

    with csv_path.open(encoding="utf-8-sig", newline="") as fh:
        reader = csv.reader(fh)
        for raw in reader:
            # Pad to at least 15 columns
            row = raw + [""] * max(0, 15 - len(raw))

            cell0 = row[0].strip()

            # ── Extract year & term from metadata ─────────────────────────
            if not year:
                m = _YEAR_TERM_RE.search(" ".join(row))
                if m:
                    year = int(m.group(1))
                    term = int(m.group(2))

            # ── Detect grade section header ────────────────────────────────
            gm = _GRADE_SECTION_RE.match(cell0)
            if gm:
                current_grade = int(gm.group(1))
                skip_next = 2   # skip: column names row + sub-header row
                continue

            if skip_next > 0:
                skip_next -= 1
                continue

            # ── Blank row ─────────────────────────────────────────────────
            if not cell0:
                continue

            # ── Data row ──────────────────────────────────────────────────
            if current_grade is None:
                continue

            # Remove grade suffix from subject name, e.g. "Creative Arts (Gr 08)"
            subj_raw = _GRADE_SUFFIX_RE.sub("", cell0).strip().rstrip(",")
            code = _NAME_TO_CODE.get(subj_raw.lower())
            if not code:
                continue   # Unknown subject — skip silently

            rows.append({
                "year":             year,
                "term":             term,
                "grade":            current_grade,
                "subject":          code,
                "avg_mark":         _float(row[2]),
                "l1":               _int(row[3]),
                "l2":               _int(row[4]),
                "l3":               _int(row[5]),
                "l4":               _int(row[6]),
                "l5":               _int(row[7]),
                "l6":               _int(row[8]),
                "l7":               _int(row[9]),
                "absent_incomplete": _int(row[13]),
                "total_learners":   _int(row[14]),
            })

    return year, term, rows
