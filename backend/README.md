# Night Shift Coverage Agent — Backend

Python/FastAPI backend for the HR night-shift coverage agent. It reads an uploaded
hospital roster workbook, deterministically finds and ranks safe cover for a sick
employee, drafts (mock) outreach, and **always requires HR approval before contact**.

The frontend lives in `../web/` and is task-agnostic — do not put backend logic there.

## Architecture

```
POST /api/run  (multipart: message, task_id, files[])
   │  saves uploads to a temp dir (basename only, no path traversal)
   ▼
LangGraph StateGraph (app/agent/graph.py), typed state (app/agent/state.py):
   receive_request → save_uploaded_files → convert_unsupported_files (MarkItDown)
   → parse_workbook (pandas/openpyxl) → scan_prompt_injection → extract_scenario
   → apply_eligibility_rules → rank_candidates → draft_outreach_with_gemini
   → validate_artifact → require_human_review → finish
   ▼
streaming NDJSON: trace* → partial → artifact → evaluation → human_review → done
```

- **Hard eligibility + ranking are deterministic Python** (`app/hr/`). Gemini cannot
  override them.
- **Gemini (`app/llm/gemini.py`) is used only for language tasks** — drafting outreach
  text and a short HR summary. It receives only sanitized, masked text. If
  `GOOGLE_API_KEY` is unset or the call fails, it falls back to deterministic
  templates (no crash).
- **Office files are never sent raw to the model.** MarkItDown converts them to
  Markdown for model-readable context; pandas/openpyxl is the source of truth for
  eligibility.
- **PII**: phone numbers are masked everywhere (traces, artifact, model prompts).

## Run

```bash
cd backend
python3.11 -m venv .venv          # Python 3.11+ required (langgraph/deepagents)
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env              # add GOOGLE_API_KEY for real Gemini drafting (optional)
uvicorn app.main:app --reload --port 8000
```

### Frontend

```bash
cd web
npm install
NEXT_PUBLIC_API_URL=http://localhost:8000/api/run npm run dev
```

### Tests

```bash
cd backend
source .venv/bin/activate
pytest
```

## Environment

| Var | Default | Purpose |
|-----|---------|---------|
| `GOOGLE_API_KEY` | — | Gemini key. Unset → deterministic outreach templates. |
| `GEMINI_MODEL` | `gemini-2.5-flash-lite` | Model id. |
| `CORS_ORIGINS` | `http://localhost:3000,http://localhost:3001` | Allowed frontend origins. |
| `MOCK_OUTREACH` | `true` | Outreach is always mock — no real messages are ever sent. |

## Notes / limitations

- Requires **Python 3.11+** (3.9 fails: `langgraph`, `deepagents`, recent `fastapi`
  all require ≥3.10/3.11).
- `deepagents` installs cleanly and is available, but the agent is built directly on
  **LangGraph** (`StateGraph`) because the workflow is a deterministic pipeline with a
  hard error short-circuit — that maps to an explicit graph, not a deep-agent planner.
  No deep-agent planning loop is used.
- `markitdown[all]` installed successfully (Office + PDF extras). If the `[all]` extra
  ever fails in another environment, fall back to plain `markitdown`; only the
  model-readable Markdown context degrades — deterministic eligibility is unaffected
  because it uses pandas/openpyxl.
- The scenario decision time is treated as Europe/Berlin summer time (UTC+2).
