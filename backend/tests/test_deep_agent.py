"""Smoke checks for the Deep Agent layer.

Proves: deep_agent imports, build_deep_agent() returns an agent object, and the
deterministic tools are registered AND actually call the deterministic functions
(the LLM never decides eligibility).
"""
import os

from app.agent import deep_agent
from app.agent.deep_agent import RunContext, build_tools, build_deep_agent
from app.hr.eligibility import filter_candidates
from conftest import make_scenario, roster_row, weekly_row


def _ctx():
    rows = [roster_row(employee_id="HOSP-9001"), roster_row(employee_id="HOSP-9002")]
    weeklies = [weekly_row("HOSP-9001"), weekly_row("HOSP-9002")]
    return RunContext(scenario=make_scenario(), roster=rows, weekly=weeklies)


def test_imports_and_tools_registered():
    ctx = _ctx()
    tools = build_tools(ctx)
    names = [t.name for t in tools]
    assert names == [
        "parse_workbook_tool", "filter_candidates_tool", "rank_candidates_tool",
        "draft_outreach_tool", "validate_artifact_tool",
    ]


def test_tools_call_deterministic_functions():
    ctx = _ctx()
    tools = {t.name: t for t in build_tools(ctx)}
    # filter tool must match the deterministic function exactly
    elig, rej = filter_candidates(ctx.roster, ctx.weekly, ctx.scenario)
    out = tools["filter_candidates_tool"].invoke({})
    assert f"{len(elig)} eligible" in out
    # rank tool populates ctx deterministically
    tools["rank_candidates_tool"].invoke({})
    assert ctx.ranked is not None and len(ctx.ranked) == len(elig)
    # validate tool always asserts human review
    v = tools["validate_artifact_tool"].invoke({})
    assert "requires_human_review=True" in v and "real_messages_sent=False" in v


def test_build_deep_agent_returns_agent():
    # Model is constructed (not invoked); a dummy key lets construction succeed offline.
    prev = os.environ.get("GOOGLE_API_KEY")
    os.environ["GOOGLE_API_KEY"] = "test-build-only"
    try:
        agent = build_deep_agent(_ctx())
        assert agent is not None and hasattr(agent, "invoke")
    finally:
        if prev is None:
            os.environ.pop("GOOGLE_API_KEY", None)
        else:
            os.environ["GOOGLE_API_KEY"] = prev


def test_unavailable_without_key(monkeypatch):
    # No key -> Deep Agent disabled -> deterministic pipeline owns the decision.
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    assert deep_agent.deep_agent_available() is False
