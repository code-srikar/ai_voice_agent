from fastapi import APIRouter, UploadFile, File, Path
from app.models.schemas import AgentChatResponse
from app.services import stt, tts, llm
from app.core.config import get_settings
from app.core.logging import logger

router = APIRouter(prefix="/agent", tags=["agent"])
settings = get_settings()

@router.post("/chat/{session_id}", response_model=AgentChatResponse)
async def agent_chat(
    session_id: str = Path(...),
    file: UploadFile = File(...),
):
    audio_bytes = await file.read()

    user_text, stt_err = stt.transcribe_bytes(audio_bytes)
    if stt_err or not user_text:
        logger.warning("STT error for session %s: %s", session_id, stt_err)
        fb_url = tts.synthesize_fallback()
        return AgentChatResponse(
            user_text="",
            reply_text=settings.FALLBACK_MESSAGE,
            audio_url=fb_url or "",
        )

    llm.append_message(session_id, "user", user_text)

    reply_text, llm_err = llm.generate_with_history(session_id, user_text)
    if llm_err or not reply_text:
        logger.warning("LLM error for session %s: %s", session_id, llm_err)
        fb_url = tts.synthesize_fallback()
        return AgentChatResponse(
            user_text=user_text,
            reply_text=settings.FALLBACK_MESSAGE,
            audio_url=fb_url or "",
        )

    audio_url, tts_err = tts.synthesize(reply_text)
    if tts_err or not audio_url:
        logger.warning("TTS error for session %s: %s", session_id, tts_err)
        fb_url = tts.synthesize_fallback()
        return AgentChatResponse(
            user_text=user_text,
            reply_text=reply_text,
            audio_url=fb_url or "",
        )

    return AgentChatResponse(
        user_text=user_text,
        reply_text=reply_text,
        audio_url=audio_url,
    )
