"""Thin Gemini wrapper. Returns None on any failure so callers fall back deterministically.

Gemini is used ONLY for language tasks (drafting outreach, polishing a summary).
It never decides eligibility.
"""
import os


def gemini_available() -> bool:
    return bool(os.getenv("GOOGLE_API_KEY"))


def generate(system: str, user: str) -> str | None:
    """One-shot generation. Returns text, or None if the model is unavailable/errors."""
    if not gemini_available():
        return None
    try:
        from langchain_google_genai import ChatGoogleGenerativeAI
        from langchain_core.messages import SystemMessage, HumanMessage

        model = os.getenv("GEMINI_MODEL", "gemini-2.5-flash-lite")
        llm = ChatGoogleGenerativeAI(model=model, temperature=0.2)
        resp = llm.invoke([SystemMessage(content=system), HumanMessage(content=user)])
        text = (resp.content or "").strip() if hasattr(resp, "content") else str(resp).strip()
        return text or None
    except Exception:
        # Network/auth/dep issues -> deterministic fallback handles it.
        return None
