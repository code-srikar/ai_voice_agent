from typing import Optional
from murf import Murf
from app.core.config import get_settings
from app.core.logging import logger

settings = get_settings()
_murf = Murf(api_key=settings.MURF_API_KEY) if settings.MURF_API_KEY else None

def synthesize(text: str) -> tuple[Optional[str], Optional[str]]:
    """
    Text -> Murf audio URL. Returns (audio_url, error).
    """
    if not _murf or not settings.MURF_API_KEY:
        return None, "MURF_API_KEY not set"

    try:
        text = text[:3000]
        result = _murf.text_to_speech.generate(
            format="MP3",
            sample_rate=44100.0,
            text=text,
            voice_id=settings.MURF_VOICE_ID,
        )
        audio_url = getattr(result, "audio_url", None) or getattr(result, "url", None)
        if not audio_url:
            return None, "Murf did not return audio URL."
        return audio_url, None
    except Exception as e:
        logger.exception("Murf TTS failed")
        return None, str(e)

def synthesize_fallback() -> Optional[str]:
    if not _murf:
        return None
    url, err = synthesize(settings.FALLBACK_MESSAGE)
    if err:
        logger.error("Fallback TTS failed: %s", err)
        return None
    return url
