"""Deterministic ranking of already-eligible candidates. Never overrides hard rules."""
import re

_PERSONA_KEYWORDS = ["last-minute", "last minute", "night", "flexible", "reliable", "float"]


def rank_candidates(eligible: list[dict], scenario) -> list[dict]:
    """Score + stable-sort. Returns new list with `score` and `score_breakdown` added."""
    scored = [dict(c, **_score(c, scenario)) for c in eligible]
    scored.sort(key=lambda c: (
        -c["score"],
        0 if c["department"] == scenario.department else 1,  # ICU first
        -c["headroom_after_cover"],
        c["employee_id"],
    ))
    return scored


def _score(c: dict, scenario) -> dict:
    breakdown = {}
    s = 0

    if c["department"] == scenario.department:
        breakdown["icu_match"] = 30
        s += 30
    if c["overtime_ok"]:
        breakdown["overtime_ok"] = 10
        s += 10

    pref = (c["shift_preference"] or "").lower()
    if "night" in pref:
        breakdown["night_pref"] = 10
        s += 10
    elif "flexible" in pref:
        breakdown["flexible_pref"] = 6
        s += 6

    contract = (c["contract"] or "").lower()
    if "per-diem" in contract or "per diem" in contract or "flexible" in contract:
        breakdown["flexible_contract"] = 8
        s += 8

    # Weekly-hours headroom: up to +15 (1 pt/hour, capped).
    headroom_pts = max(0, min(15, c["headroom_after_cover"]))
    breakdown["headroom"] = headroom_pts
    s += headroom_pts

    persona = (c.get("persona") or "").lower()
    if any(re.search(re.escape(k), persona) for k in _PERSONA_KEYWORDS):
        breakdown["persona"] = 10
        s += 10

    return {"score": s, "score_breakdown": breakdown}
