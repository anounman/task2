"""Convert Office files to Markdown so we never hand raw binaries to Gemini."""
from pathlib import Path

OFFICE_EXTENSIONS = {
    ".xlsx", ".xls",
    ".docx", ".doc",
    ".pptx", ".ppt",
}


def needs_markitdown(filename: str) -> bool:
    return Path(filename).suffix.lower() in OFFICE_EXTENSIONS


def convert_to_markdown(file_path: str) -> str:
    # Imported lazily: markitdown[all] pulls heavy deps; only load when used.
    from markitdown import MarkItDown

    md = MarkItDown()
    result = md.convert(file_path)
    text = result.text_content or ""
    if not text.strip():
        raise ValueError(f"MarkItDown produced empty Markdown for {file_path}")
    return text
