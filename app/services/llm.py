from typing import Dict, List, Tuple
from google import genai
from app.core.config import get_settings
from app.core.logging import logger

settings = get_settings()
_client = genai.Client(api_key=settings.GEMINI_API_KEY) if settings.GEMINI_API_KEY else None

CHAT_HISTORY: Dict[str, List[dict]] = {}

def append_message(session_id: str, role: str, content: str) -> None:
    if session_id not in CHAT_HISTORY:
        CHAT_HISTORY[session_id] = []
    CHAT_HISTORY[session_id].append({"role": role, "content": content})

    total = 0
    trimmed: List[dict] = []
    for msg in reversed(CHAT_HISTORY[session_id]):
        length = len(msg["content"])
        if total + length > settings.MAX_HISTORY_CHARS:
            break
        trimmed.append(msg)
        total += length
    CHAT_HISTORY[session_id] = list(reversed(trimmed))

def build_contents(session_id: str, user_text: str) -> list[dict]:
    history = CHAT_HISTORY.get(session_id, [])
    contents: list[dict] = []
    for msg in history:
        contents.append({"role": msg["role"], "parts": [{"text": msg["content"]}]})
    contents.append({"role": "user", "parts": [{"text": user_text}]})
    return contents

def generate_single_turn(prompt: str) -> Tuple[str | None, str | None]:
    if not _client:
        return None, "GEMINI_API_KEY not set"
    try:
        resp = _client.models.generate_content(
            model=settings.GEMINI_MODEL,
            contents=prompt,
        )
        text = (getattr(resp, "text", "") or "").strip()
        if not text:
            return None, "Empty reply from LLM."
        return text, None
    except Exception as e:
        logger.exception("Gemini single-turn failed")
        return None, str(e)

def generate_with_history(session_id: str, user_text: str) -> Tuple[str | None, str | None]:
    if not _client:
        return None, "GEMINI_API_KEY not set"
    try:
        contents = build_contents(session_id, user_text)
        resp = _client.models.generate_content(
            model=settings.GEMINI_MODEL,
            contents=contents,
        )
        text = (getattr(resp, "text", "") or "").strip()
        if not text:
            return None, "Empty reply from LLM."
        append_message(session_id, "model", text)
        return text, None
    except Exception as e:
        logger.exception("Gemini multi-turn failed")
        return None, str(e)
