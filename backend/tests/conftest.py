"""Shared test factories."""
from app.hr.models import Scenario


def make_scenario(**over):
    base = dict(
        decision_time="2026-06-20T18:30:00+02:00",
        sick_employee_id="HOSP-1059",
        sick_employee_name="Felix Haddad",
        role_needed="Registered Nurse",
        department="ICU",
        missing_shift="Night",
        shift_start="2026-06-20T19:00:00+02:00",
        shift_end="2026-06-21T07:00:00+02:00",
        required_certifications=["BLS", "ACLS"],
        shift_duration_hours=12,
        rest_cutoff="2026-06-20T08:30:00+02:00",
    )
    base.update(over)
    return Scenario(**base)


def roster_row(**over):
    base = dict(
        employee_id="HOSP-2001", first_name="Test", last_name="Nurse",
        role="Registered Nurse", department="ICU",
        certifications=["BLS", "ACLS"], contract="Per-diem",
        max_hours_per_week=48, shift_preference="Night", overtime_ok=True,
        status="Active", persona="reliable night float nurse",
        last_clock_in_kind="time", last_clock_in="2026-06-17T07:00:00+02:00",
        last_clock_out_kind="time", last_clock_out="2026-06-17T19:00:00+02:00",
        phone="+49 172 555 7807",
    )
    base.update(over)
    return base


def weekly_row(emp_id="HOSP-2001", sat="O", sched=24):
    return {"employee_id": emp_id, "name": "Test Nurse", "role": "Registered Nurse",
            "department": "ICU", "sat_06_20": sat, "scheduled_hours_next_7d": sched}
