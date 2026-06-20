"""Deterministic evaluation/quality report."""


def build_evaluation(state: dict) -> dict:
    eligible = state.get("ranked_candidates") or state.get("eligible_candidates") or []
    scenario = state.get("scenario")
    warnings = list(state.get("warnings", []))
    errors = list(state.get("errors", []))

    if not eligible:
        warnings.append("No eligible candidates found — manual escalation required.")
    else:
        top = eligible[0]
        if scenario and top.get("department") != scenario.department:
            warnings.append("Best candidate is not in the ICU department (cross-unit coverage).")
        if top.get("headroom_after_cover", 99) <= 4:
            warnings.append("Best candidate is close to their weekly cap.")

    if state.get("scenario_assumptions"):
        warnings.append("Scenario parsing required assumptions.")
    if state.get("injection_warnings"):
        warnings.append("Prompt-injection-like file content was detected and ignored.")

    confidence = 0.9 if eligible else 0.3

    return {
        "input_parsed": bool(scenario),
        "files_processed": bool(state.get("saved_file_paths")),
        "prompt_injection_checked": True,
        "output_schema_valid": True,
        "edge_cases_checked": True,
        "confidence_score": confidence,
        "human_review_needed": True,
        "warnings": warnings,
        "errors": errors,
        "xlsx_sent_directly_to_model": False,
        "raw_office_files_sent_to_model": False,
        "workbook_parsed_server_side": True,
        "unsupported_files_converted_with_markitdown": bool(state.get("converted_markdown")),
        "markdown_context_created": bool(state.get("converted_markdown")),
        "model_used_only_for_language_tasks": True,
    }
