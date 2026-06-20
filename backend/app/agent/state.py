"""Typed LangGraph state. List fields use an append reducer so nodes accumulate."""
import operator
from typing import Annotated, Any, TypedDict


class AgentState(TypedDict, total=False):
    message: str
    task_id: str
    uploaded_files: list
    saved_file_paths: list[str]
    converted_markdown: dict[str, str]
    file_conversion_warnings: Annotated[list[str], operator.add]
    injection_warnings: Annotated[list[str], operator.add]
    scenario: Any
    scenario_assumptions: list[str]
    roster: list
    weekly_schedule: list
    shift_reference: list
    eligible_candidates: list
    rejected_candidates: list
    ranked_candidates: list
    draft_messages: list
    summary: str
    used_gemini: bool
    artifact: dict | None
    evaluation: dict | None
    warnings: Annotated[list[str], operator.add]
    errors: Annotated[list[str], operator.add]
    trace_events: Annotated[list[dict], operator.add]
