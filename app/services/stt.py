from typing import Optional
import assemblyai as aai
from app.core.config import get_settings
from app.core.logging import logger

settings = get_settings()
aai.settings.api_key = settings.ASSEMBLYAI_API_KEY
_transcriber = aai.Transcriber()

def transcribe_bytes(audio_bytes: bytes) -> tuple[Optional[str], Optional[str]]:
    """
    Returns (text, error). If error is not None, text will be None.
    """
    if not settings.ASSEMBLYAI_API_KEY:
        return None, "ASSEMBLYAI_API_KEY not set"

    try:
        transcript = _transcriber.transcribe(audio_bytes)
        if transcript.error:
            logger.error("AssemblyAI error: %s", transcript.error)
            return None, transcript.error
        text = (transcript.text or "").strip()
        if not text:
            return None, "No text detected in audio."
        return text, None
    except Exception as e:
        logger.exception("STT transcription failed")
        return None, str(e)
