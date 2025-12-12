import os
from functools import lru_cache
from dotenv import load_dotenv

load_dotenv()

class Settings:
    PROJECT_NAME: str = "AI Voice Agent"

    # Murf
    MURF_API_KEY: str | None = os.getenv("MURF_API_KEY")
    MURF_VOICE_ID: str = os.getenv("MURF_VOICE_ID", "en-US-natalie")

    # AssemblyAI
    ASSEMBLYAI_API_KEY: str | None = os.getenv("ASSEMBLYAI_API_KEY")

    # Gemini
    GEMINI_API_KEY: str | None = os.getenv("GEMINI_API_KEY")
    GEMINI_MODEL: str = "gemini-2.5-flash"

    FALLBACK_MESSAGE: str = (
        "I'm having trouble connecting right now. Please try again in a bit."
    )

    # Chat history limits (non-streaming)
    MAX_HISTORY_CHARS: int = 4000

    # Streaming / Murf WS
    MURF_WS_URL: str = "wss://api.murf.ai/v1/ws/speech/generate"  # confirm in docs[web:73][web:55]
    MURF_CONTEXT_ID: str = "day20-streaming-context-1"


@lru_cache
def get_settings() -> Settings:
    return Settings()
