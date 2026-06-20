"""Outreach drafting. Mock-only: no real messages are ever sent."""
from ..agent.prompts import OUTREACH_SYSTEM, SUMMARY_SYSTEM
from ..llm.gemini import generate


def _template_message(first_name: str, scenario) -> str:
    return (
        f"Hi {first_name}, HR has an urgent ICU night-shift gap tonight, 19:00–07:00. "
        "You appear eligible and within hours. Are you available to cover? Please reply YES/NO."
    )


def draft_messages(ranked: list[dict], scenario, top_n: int = 3) -> tuple[list[dict], bool]:
    """Draft outreach for the top candidates. Returns (messages, used_gemini)."""
    used_gemini = False
    messages = []
    for c in ranked[:top_n]:
        first = c.get("first_name") or c.get("name", "").split(" ")[0]
        text = None
        # Gemini gets only masked, sanitized context — never raw phone numbers.
        ctx = (
            f"Candidate first name: {first}\n"
            f"Department needed: {scenario.department}\n"
            f"Shift: Night 19:00-07:00, {scenario.missing_shift}\n"
        )
        out = generate(OUTREACH_SYSTEM, ctx)
        if out:
            text, used_gemini = out, True
        else:
            text = _template_message(first, scenario)
        messages.append({
            "employee_id": c["employee_id"],
            "to": c["masked_phone"],
            "message": text,
            "status": "draft",
            "sent": False,
        })
    return messages, used_gemini


def summarize(top: dict | None, scenario) -> tuple[str, bool]:
    """Short HR-facing summary. Deterministic for clean, safe, consistent wording.
    Returns (text, used_gemini) — used_gemini always False here.
    """
    if not top:
        return ("No eligible staff found for tonight's ICU night shift — manual escalation required.", False)
    dept = top["department"]
    article = "an" if dept[:1].lower() in "aeiou" else "a"
    duration = getattr(scenario, "shift_duration_hours", 12)
    text = (
        f"{top['name']}, {article} {dept} {top['role']}, is the recommended cover option "
        f"with a score of {top['score']}. They are available for the {duration}-hour night shift "
        f"and remain within their {top['max_hours_per_week']}-hour weekly cap. "
        "HR approval is required before contacting anyone."
    )
    return (text, False)
