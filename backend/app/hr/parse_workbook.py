"""Deterministic workbook parsing with pandas/openpyxl. Source of truth for eligibility."""
import re
from datetime import datetime, timedelta, timezone

import pandas as pd

from .models import (
    ROSTER_COLUMNS, WEEKLY_COLUMNS, REQUIRED_SHEETS, ON_SHIFT_MARKERS,
    Scenario, WorkbookError,
)

# Scenario is a fixed German hospital case; CEST = UTC+2 in June.
TZ = timezone(timedelta(hours=2))
_MONTHS = {m.lower(): i for i, m in enumerate(
    ["", "January", "February", "March", "April", "May", "June", "July",
     "August", "September", "October", "November", "December"])}


def _clean(v):
    if v is None or (isinstance(v, float) and pd.isna(v)):
        return None
    if isinstance(v, str):
        s = v.strip()
        return s or None
    return v


def _clock_value(v):
    """Return ('on_shift', None) / ('time', datetime) / ('missing', None)."""
    c = _clean(v)
    if c is None:
        return ("missing", None)
    if isinstance(c, str) and c.strip().lower() in ON_SHIFT_MARKERS:
        return ("on_shift", None)
    if isinstance(c, (pd.Timestamp, datetime)):
        dt = pd.Timestamp(c).to_pydatetime()
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=TZ)
        return ("time", dt)
    # Try parsing a string timestamp.
    try:
        dt = pd.Timestamp(str(c)).to_pydatetime().replace(tzinfo=TZ)
        return ("time", dt)
    except Exception:
        return ("missing", None)


def parse_workbook(path: str) -> dict:
    """Parse the workbook into typed rows + scenario. Raises WorkbookError on bad input."""
    try:
        xl = pd.ExcelFile(path, engine="openpyxl")
    except Exception as e:
        raise WorkbookError(f"Could not open workbook: {e}") from e

    missing = [s for s in REQUIRED_SHEETS if s not in xl.sheet_names]
    if missing:
        raise WorkbookError(f"Missing required sheet(s): {', '.join(missing)}")

    roster = _parse_roster(xl)
    weekly = _parse_weekly(xl)
    shift_ref = _parse_shift_reference(xl)
    scenario = _parse_scenario(xl)

    return {
        "roster": roster,
        "weekly_schedule": weekly,
        "shift_reference": shift_ref,
        "scenario": scenario,
    }


def _require_columns(df: pd.DataFrame, required: list[str], sheet: str):
    missing = [c for c in required if c not in df.columns]
    if missing:
        raise WorkbookError(f"{sheet} missing required column(s): {', '.join(missing)}")


def _parse_roster(xl) -> list[dict]:
    df = xl.parse("Roster", engine="openpyxl")
    _require_columns(df, ROSTER_COLUMNS, "Roster")
    rows = []
    for _, r in df.iterrows():
        emp_id = _clean(r["Employee ID"])
        if not emp_id:
            continue
        ci_kind, ci_dt = _clock_value(r["Last Clock In"])
        co_kind, co_dt = _clock_value(r["Last Clock Out"])
        certs = _clean(r["Certifications"]) or ""
        rows.append({
            "employee_id": emp_id,
            "first_name": _clean(r["First Name"]) or "",
            "last_name": _clean(r["Last Name"]) or "",
            "role": _clean(r["Role"]) or "",
            "department": _clean(r["Department"]) or "",
            "certifications": [c.strip() for c in re.split(r"[,/]", certs) if c.strip()],
            "contract": _clean(r["Contract"]) or "",
            "max_hours_per_week": _num(r["Max Hrs/Week"]),
            "shift_preference": _clean(r["Shift Preference"]) or "",
            "overtime_ok": str(_clean(r["Overtime OK"]) or "").strip().lower() in ("yes", "true", "y"),
            "status": _clean(r["Status"]) or "",
            "persona": _clean(r["Persona / Notes"]) or "",
            "last_clock_in_kind": ci_kind,
            "last_clock_in": ci_dt.isoformat() if ci_dt else None,
            "last_clock_out_kind": co_kind,
            "last_clock_out": co_dt.isoformat() if co_dt else None,
            "phone": _clean(r["Phone"]) or "",
        })
    return rows


def _parse_weekly(xl) -> list[dict]:
    df = xl.parse("Weekly_Schedule", engine="openpyxl")
    _require_columns(df, WEEKLY_COLUMNS, "Weekly_Schedule")
    rows = []
    for _, r in df.iterrows():
        emp_id = _clean(r["Employee ID"])
        if not emp_id:
            continue
        rows.append({
            "employee_id": emp_id,
            "name": _clean(r["Name"]) or "",
            "role": _clean(r["Role"]) or "",
            "department": _clean(r["Department"]) or "",
            "sat_06_20": _clean(r["Sat 06/20"]),
            "scheduled_hours_next_7d": _num(r["Scheduled Hrs (next 7d)"]),
        })
    return rows


def _parse_shift_reference(xl) -> list[dict]:
    df = xl.parse("Shift_Reference", engine="openpyxl")
    rows = []
    for _, r in df.iterrows():
        code = _clean(r.get("Code"))
        if not code or str(code).lower().startswith("note"):
            continue
        rows.append({
            "code": code,
            "shift": _clean(r.get("Shift")),
            "start": str(_clean(r.get("Start")) or ""),
            "end": str(_clean(r.get("End")) or ""),
            "hours": _num(r.get("Hours")),
        })
    return rows


def _num(v):
    c = _clean(v)
    if c is None:
        return None
    try:
        return int(float(c))
    except (ValueError, TypeError):
        return None


def _parse_scenario(xl) -> Scenario:
    df = xl.parse("Scenario", engine="openpyxl", header=None)
    kv = {}
    for _, r in df.iterrows():
        label = _clean(r[0])
        value = _clean(r[1]) if df.shape[1] > 1 else None
        if label and value:
            kv[str(label).rstrip(":").strip().lower()] = str(value)

    assumptions: list[str] = []

    def find(*needles):
        for k, v in kv.items():
            if any(n in k for n in needles):
                return v
        return None

    # Decision time
    raw_dt = find("date / time of decision", "decision")
    decision = _parse_decision_dt(raw_dt, assumptions)

    # Sick employee
    raw_sick = find("calling in sick", "employee calling") or "Felix Haddad (HOSP-1059)"
    m = re.search(r"\(?(HOSP-\d+)\)?", raw_sick)
    sick_id = m.group(1) if m else "HOSP-1059"
    sick_name = re.sub(r"\(?HOSP-\d+\)?", "", raw_sick).strip(" ()") or "Felix Haddad"
    if not m:
        assumptions.append("Sick employee ID not found in scenario; assumed HOSP-1059.")

    role = find("role") or "Registered Nurse"
    dept = find("department") or "ICU"

    raw_certs = find("certification") or "BLS, ACLS"
    certs = [c.strip() for c in re.split(r"[,/]", re.sub(r"\(.*?\)", "", raw_certs)) if c.strip()]
    if not certs:
        certs = ["BLS", "ACLS"]

    # Shift times from decision date. Night = 19:00 -> 07:00 next day.
    shift_start = decision.replace(hour=19, minute=0, second=0, microsecond=0)
    shift_end = shift_start + timedelta(hours=12)
    rest_cutoff = decision.replace(hour=8, minute=30, second=0, microsecond=0)

    return Scenario(
        decision_time=decision.isoformat(),
        sick_employee_id=sick_id,
        sick_employee_name=sick_name,
        role_needed=role,
        department=dept,
        missing_shift="Night",
        shift_start=shift_start.isoformat(),
        shift_end=shift_end.isoformat(),
        required_certifications=certs,
        shift_duration_hours=12,
        rest_cutoff=rest_cutoff.isoformat(),
        assumptions=assumptions,
    )


def _parse_decision_dt(raw: str | None, assumptions: list[str]) -> datetime:
    fallback = datetime(2026, 6, 20, 18, 30, tzinfo=TZ)
    if not raw:
        assumptions.append("Decision time missing; assumed Sat 2026-06-20 18:30 CEST.")
        return fallback
    # e.g. "Saturday 20 June 2026, 18:30 (just before...)"
    m = re.search(r"(\d{1,2})\s+([A-Za-z]+)\s+(\d{4}).*?(\d{1,2}):(\d{2})", raw)
    if not m:
        assumptions.append(f"Could not parse decision time {raw!r}; assumed 2026-06-20 18:30 CEST.")
        return fallback
    day, mon, year, hh, mm = m.groups()
    month = _MONTHS.get(mon.lower())
    if not month:
        assumptions.append(f"Unknown month in {raw!r}; assumed June.")
        month = 6
    return datetime(int(year), month, int(day), int(hh), int(mm), tzinfo=TZ)
