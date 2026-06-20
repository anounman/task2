"""Deterministic hard-constraint filtering. Gemini can NEVER override this."""
from datetime import datetime

from .models import NURSE_ROLES, REQUIRED_CERTS
from ..utils.pii import mask_phone

SHIFT_HOURS = 12


def filter_candidates(roster: list[dict], weekly: list[dict], scenario) -> tuple[list[dict], list[dict]]:
    """Return (eligible, rejected). Each candidate is enriched with reasons/warnings."""
    weekly_by_id = {w["employee_id"]: w for w in weekly}
    rest_cutoff = datetime.fromisoformat(scenario.rest_cutoff)
    required_certs = set(scenario.required_certifications) or REQUIRED_CERTS

    eligible, rejected = [], []
    for r in roster:
        verdict = _evaluate(r, weekly_by_id.get(r["employee_id"]), scenario, rest_cutoff, required_certs)
        if verdict["eligible"]:
            eligible.append(verdict)
        else:
            rejected.append({
                "employee_id": r["employee_id"],
                "name": f'{r["first_name"]} {r["last_name"]}'.strip(),
                "role": r["role"],
                "department": r["department"],
                "reason": verdict["reject_reason"],
            })
    return eligible, rejected


def _evaluate(r, w, scenario, rest_cutoff, required_certs) -> dict:
    reasons: list[str] = []
    warnings: list[str] = []

    def reject(msg):
        return {"eligible": False, "reject_reason": msg, **_base(r)}

    # 1. Not the sick employee.
    if r["employee_id"] == scenario.sick_employee_id:
        return reject("Is the employee who called in sick")

    # 2. Role: RN or Charge Nurse.
    if r["role"] not in NURSE_ROLES:
        return reject(f'Role {r["role"]!r} cannot staff ICU (needs Registered Nurse or Charge Nurse)')

    # 3. Active.
    if r["status"] != "Active":
        return reject(f'Status is {r["status"]!r}, not Active')

    # 4. Both required certs.
    certs = set(r["certifications"])
    missing_certs = required_certs - certs
    if missing_certs:
        return reject(f'Missing certification(s): {", ".join(sorted(missing_certs))}')

    # 5. Off tonight (Sat 06/20 == "O").
    if w is None:
        return reject("No weekly schedule row — cannot confirm availability (unsafe)")
    sat = w.get("sat_06_20")
    if sat is None:
        return reject("Saturday schedule cell empty — cannot confirm off (unsafe)")
    if str(sat).strip().upper() != "O":
        return reject(f'Already scheduled Sat 06/20 (= {sat!r}), not off')

    # 6 & 7 & 8. Rest: not currently on shift, last clock-out present + before cutoff.
    co_kind = r["last_clock_out_kind"]
    if co_kind == "on_shift":
        return reject("Currently on shift")
    if co_kind == "missing":
        return reject("Missing last clock-out — cannot confirm adequate rest (unsafe)")
    co = datetime.fromisoformat(r["last_clock_out"])
    if co >= rest_cutoff:
        return reject(
            f"Last clock-out {co:%a %H:%M} is too recent (after rest cutoff {rest_cutoff:%a %H:%M})"
        )

    # 9. Weekly cap.
    sched = w.get("scheduled_hours_next_7d")
    max_hrs = r["max_hours_per_week"]
    if sched is None or max_hrs is None:
        return reject("Missing scheduled or max hours — cannot confirm weekly cap (unsafe)")
    hours_after = sched + SHIFT_HOURS
    if hours_after > max_hrs:
        return reject(f"Weekly cap breach: {sched}+{SHIFT_HOURS}={hours_after} > {max_hrs}")

    headroom = max_hrs - hours_after

    # Passed all hard rules.
    reasons = ["Active", "Off tonight", f'Has {" + ".join(sorted(required_certs))}',
               f"Within weekly cap ({hours_after}/{max_hrs}h)", "Adequately rested"]
    if r["department"] != scenario.department:
        warnings.append(f'Cross-unit coverage (from {r["department"]})')
    if headroom <= 4:
        warnings.append("Close to weekly cap")

    base = _base(r)
    base.update({
        "eligible": True,
        "reject_reason": None,
        "scheduled_hours_next_7d": sched,
        "max_hours_per_week": max_hrs,
        "hours_after_cover": hours_after,
        "headroom_after_cover": headroom,
        "reasons": reasons,
        "warnings": warnings,
    })
    return base


def _base(r) -> dict:
    return {
        "employee_id": r["employee_id"],
        "name": f'{r["first_name"]} {r["last_name"]}'.strip(),
        "first_name": r["first_name"],
        "role": r["role"],
        "department": r["department"],
        "certifications": r["certifications"],
        "contract": r["contract"],
        "shift_preference": r["shift_preference"],
        "overtime_ok": r["overtime_ok"],
        "persona": r["persona"],
        "masked_phone": mask_phone(r["phone"]),
    }
