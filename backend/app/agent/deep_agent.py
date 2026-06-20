"""Deep Agent orchestration/language layer over the deterministic pipeline.

The deepagents agent does NOT decide eligibility. It can only call tools that
wrap the deterministic Python functions (parse / filter / rank / draft /
validate). Hard rules, ranking, PII masking and the human-review requirement
all stay in plain Python (`app/hr/*`). LangGraph remains the outer state machine
and streaming controller; this agent is invoked only for the language/planning
step (drafting outreach + a short HR summary) when Gemini is configured.
"""
from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from typing import Any, Callable, List, Optional

from ..hr.eligibility import filter_candidates
from ..hr.ranking import rank_candidates
from ..hr.outreach import draft_messages, summarize
from ..hr.parse_workbook import parse_workbook
from ..llm.gemini import gemini_available
from .tools import build_artifact


@dataclass
class RunContext:
    """Per-run deterministic inputs/outputs the tools read from and write back to."""
    scenario: Any
    roster: List[dict] = field(default_factory=list)
    weekly: List[dict] = field(default_factory=list)
    workbook_path: Optional[str] = None
    eligible: Optional[List[dict]] = None
    rejected: Optional[List[dict]] = None
    ranked: Optional[List[dict]] = None
    messages: Optional[List[dict]] = None


def deep_agent_available() -> bool:
    """Deep Agent runs only when deepagents imports AND Gemini is configured."""
    if not gemini_available():
        return False
    try:
        import deepagents  # noqa: F401
        return True
    except Exception:
        return False


def build_tools(ctx: RunContext) -> List[Callable]:
    """Five tools, each a thin wrapper around a deterministic function.

    Returned as LangChain tools. They mutate `ctx` so later tools see earlier
    results. The LLM orchestrates the calls; it never computes eligibility.
    """
    from langchain_core.tools import tool

    @tool
    def parse_workbook_tool() -> str:
        """Parse the uploaded schedule workbook server-side into typed rows. Returns counts."""
        if not ctx.workbook_path:
            return "No workbook path available; rows already parsed upstream."
        parsed = parse_workbook(ctx.workbook_path)
        ctx.roster = parsed["roster"]
        ctx.weekly = parsed["weekly_schedule"]
        return f"Parsed {len(ctx.roster)} roster rows and {len(ctx.weekly)} schedule rows."

    @tool
    def filter_candidates_tool() -> str:
        """Apply the deterministic hard eligibility rules. Returns eligible/rejected counts."""
        ctx.eligible, ctx.rejected = filter_candidates(ctx.roster, ctx.weekly, ctx.scenario)
        return f"{len(ctx.eligible)} eligible, {len(ctx.rejected)} rejected by hard rules."

    @tool
    def rank_candidates_tool() -> str:
        """Deterministically rank the eligible candidates. Returns the ordered shortlist."""
        if ctx.eligible is None:
            ctx.eligible, ctx.rejected = filter_candidates(ctx.roster, ctx.weekly, ctx.scenario)
        ctx.ranked = rank_candidates(ctx.eligible, ctx.scenario)
        return json.dumps([
            {"name": c["name"], "department": c["department"], "score": c.get("score")}
            for c in ctx.ranked[:5]
        ])

    @tool
    def draft_outreach_tool() -> str:
        """Draft mock outreach messages (no real send) for the top ranked candidates."""
        ranked = ctx.ranked or []
        ctx.messages, _ = draft_messages(ranked, ctx.scenario)
        return json.dumps(ctx.messages)

    @tool
    def validate_artifact_tool() -> str:
        """Build the final artifact and confirm safety controls (human review required)."""
        artifact = build_artifact(ctx.scenario, ctx.ranked or [], ctx.rejected or [],
                                  ctx.messages or [])
        return ("Artifact built. requires_human_review="
                f"{artifact['requires_human_review']}, real_messages_sent="
                f"{artifact['outreach_plan']['real_messages_sent']}.")

    return [parse_workbook_tool, filter_candidates_tool, rank_candidates_tool,
            draft_outreach_tool, validate_artifact_tool]


SYSTEM_PROMPT = (
    "You are an HR coordination assistant for an urgent night-shift coverage case. "
    "You MUST NOT decide who is eligible yourself — call the tools, which run the "
    "deterministic hospital rules. Workflow: filter_candidates_tool, then "
    "rank_candidates_tool, then draft_outreach_tool, then validate_artifact_tool. "
    "Then write ONE short, professional, non-coercive sentence for HR summarizing the "
    "recommended candidate and that human approval is required before contacting anyone. "
    "Never send real messages. Never reveal phone numbers."
)


def build_deep_agent(ctx: RunContext):
    """Return a compiled deepagents agent wired to the deterministic tools.

    Model is passed as a `provider:model` string so construction works offline
    (the model is only initialized on invoke, which needs GEMINI/GOOGLE creds).
    """
    from deepagents import create_deep_agent

    model = f"google_genai:{os.getenv('GEMINI_MODEL', 'gemini-2.5-flash-lite')}"
    return create_deep_agent(model, build_tools(ctx), system_prompt=SYSTEM_PROMPT)


def plan_outreach_summary(ctx: RunContext) -> tuple[bool, Optional[str]]:
    """Run the Deep Agent for the language/planning step.

    Returns (ran, summary):
      ran     – True if the agent orchestrated the deterministic tools to completion.
      summary – the agent's final HR sentence, or None (caller renders deterministic).
    On any failure returns (False, None) so the caller falls back fully.
    """
    try:
        agent = build_deep_agent(ctx)
        result = agent.invoke({"messages": [
            {"role": "user",
             "content": "Plan and draft outreach for tonight's ICU night-shift gap, then give "
                        "HR a one-sentence recommendation summary."}
        ]})
        msgs = result.get("messages", []) if isinstance(result, dict) else []
        for m in reversed(msgs):
            # Only the final assistant text — skip tool calls / tool outputs
            # (e.g. deepagents' internal write_todos echoes).
            if getattr(m, "type", None) != "ai" or getattr(m, "tool_calls", None):
                continue
            content = getattr(m, "content", None)
            if isinstance(content, list):  # some providers return content parts
                content = " ".join(p.get("text", "") for p in content if isinstance(p, dict))
            if content and str(content).strip():
                return True, str(content).strip()
        return True, None  # orchestrated, but no usable final sentence
    except Exception:
        return False, None
