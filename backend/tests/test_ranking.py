from app.hr.eligibility import filter_candidates
from app.hr.ranking import rank_candidates
from conftest import make_scenario, roster_row, weekly_row


def _eligible(rows, weeklies):
    elig, _ = filter_candidates(rows, weeklies, make_scenario())
    return elig


def test_icu_beats_cross_unit():
    icu = roster_row(employee_id="HOSP-3001", department="ICU")
    other = roster_row(employee_id="HOSP-3002", department="Surgery")
    elig = _eligible([icu, other],
                     [weekly_row("HOSP-3001"), weekly_row("HOSP-3002")])
    ranked = rank_candidates(elig, make_scenario())
    assert ranked[0]["employee_id"] == "HOSP-3001"
    assert ranked[0]["score"] > ranked[1]["score"]


def test_deterministic_stable_order():
    rows = [roster_row(employee_id=f"HOSP-30{i}") for i in (10, 11, 12)]
    weeklies = [weekly_row(f"HOSP-30{i}") for i in (10, 11, 12)]
    elig = _eligible(rows, weeklies)
    a = [c["employee_id"] for c in rank_candidates(elig, make_scenario())]
    b = [c["employee_id"] for c in rank_candidates(elig, make_scenario())]
    assert a == b


def test_tie_breaks_by_employee_id():
    # Identical profiles -> tie -> lowest employee_id first.
    rows = [roster_row(employee_id="HOSP-3099"), roster_row(employee_id="HOSP-3001")]
    weeklies = [weekly_row("HOSP-3099"), weekly_row("HOSP-3001")]
    elig = _eligible(rows, weeklies)
    ranked = rank_candidates(elig, make_scenario())
    assert ranked[0]["employee_id"] == "HOSP-3001"


def test_no_eligible_returns_empty():
    # All rejected -> no candidates -> caller escalates manually.
    elig = _eligible([roster_row(status="On Leave")], [weekly_row()])
    assert rank_candidates(elig, make_scenario()) == []
