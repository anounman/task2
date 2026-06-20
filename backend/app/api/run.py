"""POST /api/run — multipart in, streaming NDJSON out. Always ends with {"type":"done"}."""
import shutil
import tempfile
from pathlib import Path

from fastapi import APIRouter, Form, UploadFile
from fastapi.responses import StreamingResponse

from ..agent.graph import GRAPH
from ..utils.streaming import ndjson

router = APIRouter()


@router.post("/api/run")
async def run(message: str = Form(""), task_id: str = Form(""),
              files: list[UploadFile] = []):
    # Save uploads to a temp dir BEFORE streaming (we need bytes here, in async ctx).
    tmpdir = tempfile.mkdtemp(prefix="coverage_")
    saved = []
    for f in files:
        if not f.filename:
            continue
        dest = Path(tmpdir) / Path(f.filename).name  # basename only — no path traversal
        with open(dest, "wb") as out:
            out.write(await f.read())
        saved.append(str(dest))

    initial = {"message": message, "task_id": task_id, "saved_file_paths": saved,
               "trace_events": []}

    def stream():
        try:
            emitted = 0
            last = {}
            for snap in GRAPH.stream(initial, stream_mode="values"):
                last = snap
                traces = snap.get("trace_events", [])
                for ev in traces[emitted:]:
                    yield ndjson(ev)
                emitted = len(traces)

            if last.get("errors"):
                yield ndjson({"type": "error",
                              "message": last["errors"][0]
                              or "Could not parse workbook safely. Please upload a valid schedule workbook."})
                yield ndjson({"type": "done"})
                return

            if last.get("summary"):
                yield ndjson({"type": "partial", "content": last["summary"]})
            if last.get("artifact"):
                yield ndjson({"type": "artifact", "artifact_type": "generic",
                              "data": last["artifact"]})
            if last.get("evaluation"):
                yield ndjson({"type": "evaluation", "data": last["evaluation"]})
            yield ndjson({"type": "human_review", "required": True,
                          "reason": "HR approval required before contacting staff."})
            yield ndjson({"type": "done"})
        except Exception as e:
            # Never leave a truncated stream — emit safe error + done.
            yield ndjson({"type": "trace", "step": "error", "status": "error",
                          "message": "Unexpected server error."})
            yield ndjson({"type": "error", "message": f"Unexpected error: {e}"})
            yield ndjson({"type": "done"})
        finally:
            shutil.rmtree(tmpdir, ignore_errors=True)

    return StreamingResponse(stream(), media_type="application/x-ndjson")
