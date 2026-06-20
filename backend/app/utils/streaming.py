"""NDJSON streaming helpers."""
import json


def ndjson(event: dict) -> str:
    """One standalone JSON object + newline. Never raises on odd types."""
    return json.dumps(event, ensure_ascii=False, default=str) + "\n"
