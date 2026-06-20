"""Deterministic builder helpers used by graph nodes (the agent's 'tools')."""


def _candidate_view(c: dict) -> dict:
    return {
        "employee_id": c["employee_id"],
        "name": c["name"],
        "role": c["role"],
        "department": c["department"],
        "certifications": c["certifications"],
        "contract": c["contract"],
        "shift_preference": c["shift_preference"],
        "overtime_ok": c["overtime_ok"],
        "scheduled_hours_next_7d": c["scheduled_hours_next_7d"],
        "max_hours_per_week": c["max_hours_per_week"],
        "hours_after_cover": c["hours_after_cover"],
        "headroom_after_cover": c["headroom_after_cover"],
        "masked_phone": c["masked_phone"],
        "score": c.get("score", 0),
        "reasons": c.get("reasons", []),
        "warnings": c.get("warnings", []),
    }


def build_artifact(scenario, ranked: list[dict], rejected: list[dict],
                   draft_messages: list[dict]) -> dict:
    top = ranked[0] if ranked else None
    return {
        "incident": scenario.to_incident(),
        "recommended_candidate": _candidate_view(top) if top else None,
        "ranked_candidates": [_candidate_view(c) for c in ranked],
        "rejection_summary": rejected,
        "outreach_plan": {
            "mode": "approval_required",
            "transport": "mock",
            "real_messages_sent": False,
            "sequence": [
                "Contact top candidate first after HR approval",
                "Wait 10 minutes",
                "Escalate to next candidate if no response",
            ],
        },
        "draft_messages": draft_messages,
        "safety_controls": {
            "human_approval_required": True,
            "real_messages_sent": False,
            "prompt_injection_checked": True,
            "pii_masked_in_trace": True,
            "hard_constraints_applied": True,
            "xlsx_sent_directly_to_model": False,
            "workbook_parsed_server_side": True,
            "unsupported_files_converted_with_markitdown": True,
            "model_used_only_for_language_tasks": True,
        },
        "requires_human_review": True,
    }
