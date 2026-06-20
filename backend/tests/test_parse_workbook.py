from pathlib import Path

import pandas as pd
import pytest

from app.hr.parse_workbook import parse_workbook
from app.hr.models import WorkbookError
from app.utils.file_conversion import needs_markitdown

WORKBOOK = Path(__file__).resolve().parents[2] / "hospital_schedule_part_2.xlsx"


@pytest.fixture(scope="module")
def parsed():
    assert WORKBOOK.exists(), f"missing fixture workbook at {WORKBOOK}"
    return parse_workbook(str(WORKBOOK))


def test_sheets_parsed(parsed):
    assert parsed["roster"] and parsed["weekly_schedule"]
    assert parsed["shift_reference"] and parsed["scenario"]


def test_scenario_resolves(parsed):
    sc = parsed["scenario"]
    assert sc.sick_employee_id == "HOSP-1059"
    assert "Felix" in sc.sick_employee_name
    assert sc.department == "ICU"
    assert sc.role_needed == "Registered Nurse"
    assert set(["BLS", "ACLS"]).issubset(set(sc.required_certifications))
    assert sc.missing_shift == "Night"
    assert sc.shift_start.startswith("2026-06-20T19:00")
    assert sc.shift_end.startswith("2026-06-21T07:00")
    assert sc.decision_time.startswith("2026-06-20T18:30")


def test_roster_typed(parsed):
    felix = next(r for r in parsed["roster"] if r["employee_id"] == "HOSP-1059")
    assert felix["role"] == "Registered Nurse"
    assert "BLS" in felix["certifications"] and "ACLS" in felix["certifications"]
    # On-shift markers parsed, not crashing.
    kinds = {r["last_clock_out_kind"] for r in parsed["roster"]}
    assert kinds & {"time", "on_shift"}


def test_solution_key_not_required(parsed):
    # Workbook ships without Solution_Key; parsing must still succeed.
    assert "scenario" in parsed


def test_missing_sheet_safe_error(tmp_path):
    bad = tmp_path / "bad.xlsx"
    with pd.ExcelWriter(bad) as w:
        pd.DataFrame({"Employee ID": ["HOSP-1"]}).to_excel(w, sheet_name="Roster", index=False)
    with pytest.raises(WorkbookError):
        parse_workbook(str(bad))


def test_missing_column_safe_error(tmp_path):
    bad = tmp_path / "bad2.xlsx"
    with pd.ExcelWriter(bad) as w:
        pd.DataFrame({"Employee ID": ["HOSP-1"]}).to_excel(w, sheet_name="Roster", index=False)
        pd.DataFrame({"Employee ID": ["HOSP-1"]}).to_excel(w, sheet_name="Weekly_Schedule", index=False)
        pd.DataFrame({"Code": ["D"]}).to_excel(w, sheet_name="Shift_Reference", index=False)
        pd.DataFrame({0: ["x"]}).to_excel(w, sheet_name="Scenario", index=False, header=False)
    with pytest.raises(WorkbookError):
        parse_workbook(str(bad))


def test_markitdown_called_for_office_exts():
    for ext in [".xlsx", ".docx", ".pptx"]:
        assert needs_markitdown(f"f{ext}")
