"""The LangGraph coverage agent. Deterministic Python tools; Gemini only drafts language.

Nodes (linear, with an error short-circuit after parsing):
  receive_request -> save_uploaded_files -> convert_unsupported_files -> parse_workbook
  -> scan_prompt_injection -> extract_scenario -> apply_eligibility_rules -> rank_candidates
  -> draft_outreach_with_gemini -> validate_artifact -> require_human_review -> finish
"""
from pathlib import Path

from langgraph.graph import StateGraph, START, END

from .state import AgentState
from .tools import build_artifact
from .deep_agent import deep_agent_available
from ..hr.parse_workbook import parse_workbook as parse_wb
from ..hr.eligibility import filter_candidates
from ..hr.ranking import rank_candidates as rank_fn
from ..hr.outreach import draft_messages, summarize
from ..hr.evaluation import build_evaluation
from ..hr.safety import scan_for_injection
from ..hr.models import WorkbookError
from ..utils.file_conversion import needs_markitdown, convert_to_markdown


def _trace(step, status, message, **extra):
    return {"type": "trace", "step": step, "status": status, "message": message, **extra}


def receive_request(state: AgentState):
    return {"trace_events": [_trace("input_received", "done", "Request received")]}


def save_uploaded_files(state: AgentState):
    n = len(state.get("saved_file_paths", []))
    return {"trace_events": [_trace("files_uploaded", "done", f"{n} file(s) saved server-side")]}


def convert_unsupported_files(state: AgentState):
    converted, warnings = {}, []
    for p in state.get("saved_file_paths", []):
        name = Path(p).name
        if needs_markitdown(name):
            try:
                converted[name] = convert_to_markdown(p)
            except Exception as e:
                warnings.append(f"MarkItDown failed for {name}: {e}")
    msg = ("Unsupported Office files converted to Markdown with MarkItDown before model use."
           if converted else "No Office files needed conversion.")
    out = {"converted_markdown": converted,
           "trace_events": [_trace("file_conversion", "done", msg)]}
    if warnings:
        out["file_conversion_warnings"] = warnings
        out["warnings"] = warnings
    return out


def parse_workbook(state: AgentState):
    xlsx = next((p for p in state.get("saved_file_paths", [])
                 if p.lower().endswith((".xlsx", ".xls"))), None)
    if not xlsx:
        return {"errors": ["No workbook (.xlsx) uploaded."],
                "trace_events": [_trace("error", "error", "No schedule workbook uploaded.")]}
    try:
        parsed = parse_wb(xlsx)
    except WorkbookError as e:
        return {"errors": [str(e)],
                "trace_events": [_trace("error", "error", f"Could not parse workbook safely: {e}")]}
    except Exception as e:  # defensive: never crash the stream
        return {"errors": [f"Unexpected parse error: {e}"],
                "trace_events": [_trace("error", "error", "Could not parse workbook safely.")]}
    return {
        "roster": parsed["roster"],
        "weekly_schedule": parsed["weekly_schedule"],
        "shift_reference": parsed["shift_reference"],
        "scenario": parsed["scenario"],
        "scenario_assumptions": parsed["scenario"].assumptions,
        "trace_events": [_trace("workbook_parsed", "done",
                                "Excel workbook parsed server-side into typed rows.")],
    }


def scan_prompt_injection(state: AgentState):
    blobs = list(state.get("converted_markdown", {}).values())
    blobs += [r.get("persona", "") for r in state.get("roster", [])]
    found = []
    for b in blobs:
        found.extend(scan_for_injection(b))
    out = {"trace_events": [_trace("prompt_injection_scan", "done",
                                   "Uploaded file content treated as untrusted data only.")]}
    if found:
        out["injection_warnings"] = found
        out["warnings"] = [f"{len(found)} prompt-injection-like snippet(s) ignored."]
    return out


def extract_scenario(state: AgentState):
    sc = state.get("scenario")
    msg = (f"Scenario: {sc.role_needed} for {sc.department} {sc.missing_shift.lower()} shift, "
           f"cover for {sc.sick_employee_name}.")
    out = {"trace_events": [_trace("extract_scenario", "done", msg)]}
    if state.get("scenario_assumptions"):
        out["warnings"] = list(state["scenario_assumptions"])
    return out


def apply_eligibility_rules(state: AgentState):
    eligible, rejected = filter_candidates(
        state["roster"], state["weekly_schedule"], state["scenario"])
    return {
        "eligible_candidates": eligible,
        "rejected_candidates": rejected,
        "trace_events": [_trace("apply_eligibility_rules", "done",
                                f"{len(eligible)} eligible, {len(rejected)} rejected by hard rules.")],
    }


def rank_candidates(state: AgentState):
    ranked = rank_fn(state["eligible_candidates"], state["scenario"])
    return {
        "ranked_candidates": ranked,
        "trace_events": [_trace("rank_candidates", "done",
                                f"Ranked {len(ranked)} candidate(s) deterministically.")],
    }


def draft_outreach_with_gemini(state: AgentState):
    scenario = state["scenario"]
    ranked = state.get("ranked_candidates", [])
    # Messages stay deterministic regardless of the agent path.
    msgs, used_gemini = draft_messages(ranked, scenario)
    # The HR-facing partial is deterministic for clean, safe, consistent wording.
    summary, _ = summarize(ranked[0] if ranked else None, scenario)
    used_deep = False

    # Deep Agent (deepagents) orchestrates the planning step over the deterministic
    # tools — only when deepagents + Gemini are both available. Its free-form text is
    # not used verbatim for the partial; the deterministic summary above is.
    if deep_agent_available():
        from .deep_agent import RunContext, plan_outreach_summary
        ctx = RunContext(
            scenario=scenario,
            roster=state.get("roster", []),
            weekly=state.get("weekly_schedule", []),
            eligible=state.get("eligible_candidates"),
            rejected=state.get("rejected_candidates"),
            ranked=ranked,
            messages=msgs,
        )
        used_deep, _ = plan_outreach_summary(ctx)

    if used_deep:
        via = "Deep Agent (deepagents + Gemini orchestrating deterministic tools)"
    elif used_gemini:
        via = "Gemini"
    else:
        via = "deterministic template (Gemini unavailable)"
    return {
        "draft_messages": msgs,
        "summary": summary,
        "used_gemini": used_deep or used_gemini or used_gem_summary,
        "trace_events": [_trace("draft_outreach", "done", f"Outreach drafted via {via}.")],
    }


def validate_artifact(state: AgentState):
    artifact = build_artifact(state["scenario"], state.get("ranked_candidates", []),
                              state.get("rejected_candidates", []),
                              state.get("draft_messages", []))
    evaluation = build_evaluation(state)
    return {
        "artifact": artifact,
        "evaluation": evaluation,
        "trace_events": [_trace("validate_artifact", "done", "Artifact + evaluation built and schema-checked.")],
    }


def require_human_review(state: AgentState):
    return {"trace_events": [_trace("require_human_review", "warning",
                                    "HR approval required before contacting staff.")]}


def finish(state: AgentState):
    return {"trace_events": [_trace("finish", "done", "Run complete.")]}


def _route_after_parse(state: AgentState):
    return "error" if state.get("errors") else "ok"


def build_graph():
    g = StateGraph(AgentState)
    g.add_node("receive_request", receive_request)
    g.add_node("save_uploaded_files", save_uploaded_files)
    g.add_node("convert_unsupported_files", convert_unsupported_files)
    g.add_node("parse_workbook", parse_workbook)
    g.add_node("scan_prompt_injection", scan_prompt_injection)
    g.add_node("extract_scenario", extract_scenario)
    g.add_node("apply_eligibility_rules", apply_eligibility_rules)
    g.add_node("rank_candidates", rank_candidates)
    g.add_node("draft_outreach_with_gemini", draft_outreach_with_gemini)
    g.add_node("validate_artifact", validate_artifact)
    g.add_node("require_human_review", require_human_review)
    g.add_node("finish", finish)

    g.add_edge(START, "receive_request")
    g.add_edge("receive_request", "save_uploaded_files")
    g.add_edge("save_uploaded_files", "convert_unsupported_files")
    g.add_edge("convert_unsupported_files", "parse_workbook")
    g.add_conditional_edges("parse_workbook", _route_after_parse,
                            {"error": "finish", "ok": "scan_prompt_injection"})
    g.add_edge("scan_prompt_injection", "extract_scenario")
    g.add_edge("extract_scenario", "apply_eligibility_rules")
    g.add_edge("apply_eligibility_rules", "rank_candidates")
    g.add_edge("rank_candidates", "draft_outreach_with_gemini")
    g.add_edge("draft_outreach_with_gemini", "validate_artifact")
    g.add_edge("validate_artifact", "require_human_review")
    g.add_edge("require_human_review", "finish")
    g.add_edge("finish", END)
    return g.compile()


GRAPH = build_graph()
