"""Typed shapes + required-column contracts for the workbook."""
from dataclasses import dataclass, field

ROSTER_COLUMNS = [
    "Employee ID", "First Name", "Last Name", "Role", "Department",
    "Certifications", "Contract", "Max Hrs/Week", "Shift Preference",
    "Overtime OK", "Status", "Persona / Notes", "Last Clock In",
    "Last Clock Out", "Phone",
]

WEEKLY_COLUMNS = [
    "Employee ID", "Name", "Role", "Department", "Sat 06/20",
    "Scheduled Hrs (next 7d)",
]

REQUIRED_SHEETS = ["Roster", "Weekly_Schedule", "Shift_Reference", "Scenario"]

ON_SHIFT_MARKERS = {"— on shift —", "-- on shift --", "on shift", "—", "-"}

NURSE_ROLES = {"Registered Nurse", "Charge Nurse"}
REQUIRED_CERTS = {"BLS", "ACLS"}


@dataclass
class Scenario:
    decision_time: str           # ISO 8601 with offset
    sick_employee_id: str
    sick_employee_name: str
    role_needed: str
    department: str
    missing_shift: str           # "Night"
    shift_start: str             # ISO
    shift_end: str               # ISO
    required_certifications: list[str]
    shift_duration_hours: int
    rest_cutoff: str             # ISO; last clock-out must be before this
    assumptions: list[str] = field(default_factory=list)

    def to_incident(self) -> dict:
        return {
            "call_out_employee_id": self.sick_employee_id,
            "call_out_employee_name": self.sick_employee_name,
            "decision_time": self.decision_time,
            "missing_shift": self.missing_shift,
            "shift_start": self.shift_start,
            "shift_end": self.shift_end,
            "department": self.department,
            "role_needed": self.role_needed,
            "required_certifications": self.required_certifications,
        }


class WorkbookError(Exception):
    """Raised for missing sheets/columns — surfaced as a safe stream error."""
