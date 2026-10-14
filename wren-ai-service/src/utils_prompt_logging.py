import json
import os
from datetime import datetime
from pathlib import Path
from typing import Any

# Logs will be written to PROMPT_LOG_DIR or default /app/prompt-logs (writable inside container)
_DEFAULT_PROMPT_LOG_DIR = "/app/prompt-logs"


def _log_dir() -> Path:
    # Prefer environment variable for flexibility/mounting
    base = os.getenv("PROMPT_LOG_DIR", _DEFAULT_PROMPT_LOG_DIR)
    d = Path(base)
    d.mkdir(parents=True, exist_ok=True)
    return d


def _ts() -> str:
    # ISO-like timestamp safe for filenames
    return datetime.now().strftime("%Y%m%d-%H%M%S-%f")


def _enabled() -> bool:
    # Global on/off switch controlled by environment variable
    return os.getenv("PROMPT_LOG_ENABLED", "true").lower() in {"1", "true", "yes", "on"}


def log_prompt(pipeline: str, prompt_text: str, meta: dict | None = None) -> Path:
    """Write an outgoing LLM prompt to a timestamped file.

    Returns the path to the written file.
    """
    if not _enabled():
        return _log_dir() / f"{_ts()}_{pipeline}_prompt.nolog"
    meta = meta or {}
    # Try to parse prompt_text as JSON to avoid embedding a giant escaped string
    try:
        parsed_content: Any = json.loads(prompt_text)
    except Exception:
        parsed_content = prompt_text
    payload = {
        "type": "prompt",
        "pipeline": pipeline,
        "timestamp": datetime.now().isoformat(timespec="seconds"),
        "meta": meta,
        "content": parsed_content,
    }
    p = _log_dir() / f"{_ts()}_{pipeline}_prompt.txt"
    # Be robust to non-JSON-serializable nested objects by falling back to str()
    p.write_text(json.dumps(payload, ensure_ascii=False, indent=2, default=str))
    return p


def log_prompt_raw_text(pipeline: str, filename_suffix: str, text: str, crlf: bool = True) -> Path:
    """Write a raw prompt text (not JSON) for easy human inspection.

    If crlf=True, converts newlines to Windows CRLF to improve readability on Windows editors.
    """
    if not _enabled():
        return _log_dir() / f"{_ts()}_{pipeline}_{filename_suffix}.nolog"
    content = text.replace("\n", "\r\n") if crlf else text
    p = _log_dir() / f"{_ts()}_{pipeline}_{filename_suffix}.raw.txt"
    p.write_text(content, encoding="utf-8")
    return p


def log_chat_preview(pipeline: str, system_prompt: str | None, user_prompt: str) -> Path:
    """Write a preview of the chat messages in the exact order sent to the LLM.

    Format:
    SYSTEM:\n<system>\n\nUSER:\n<user>
    Uses CRLF by default for readability on Windows.
    """
    if not _enabled():
        return _log_dir() / f"{_ts()}_{pipeline}_chat_preview.nolog"
    parts: list[str] = []
    if system_prompt:
        parts.append("SYSTEM:\r\n" + system_prompt)
    parts.append("USER:\r\n" + user_prompt)
    content = "\r\n\r\n".join(parts)
    p = _log_dir() / f"{_ts()}_{pipeline}_chat_preview.txt"
    p.write_text(content, encoding="utf-8")
    return p


def log_response(pipeline: str, response: Any, meta: dict | None = None) -> Path:
    """Write an incoming LLM response to a timestamped file.

    Accepts any JSON-serializable value; falls back to string.
    Returns the path to the written file.
    """
    if not _enabled():
        return _log_dir() / f"{_ts()}_{pipeline}_response.nolog"
    meta = meta or {}
    try:
        content = response if isinstance(response, (dict, list)) else str(response)
    except Exception:
        content = str(response)
    payload = {
        "type": "response",
        "pipeline": pipeline,
        "timestamp": datetime.now().isoformat(timespec="seconds"),
        "meta": meta,
        "content": content,
    }
    p = _log_dir() / f"{_ts()}_{pipeline}_response.txt"
    # Be robust to non-JSON-serializable nested objects by falling back to str()
    p.write_text(json.dumps(payload, ensure_ascii=False, indent=2, default=str))
    return p
