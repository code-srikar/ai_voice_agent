from fastapi import APIRouter, UploadFile, File
from app.models.schemas import TtsRequest, TtsResponse, TranscriptionResponse, LlmAudioResponse
from app.services import stt, tts, llm
from app.core.config import get_settings

router = APIRouter(tags=["llm"])
settings = get_settings()

@router.post("/tts", response_model=TtsResponse)
async def tts_endpoint(body: TtsRequest):
    audio_url, err = tts.synthesize(body.text)
    if err:
        fb = tts.synthesize_fallback()
        return TtsResponse(audio_url=fb or "")
    return TtsResponse(audio_url=audio_url)

@router.post("/transcribe/file", response_model=TranscriptionResponse)
async def transcribe_file(file: UploadFile = File(...)):
    audio_bytes = await file.read()
    text, err = stt.transcribe_bytes(audio_bytes)
    if err:
        return TranscriptionResponse(text="", duration=None, status=f"error: {err}")
    return TranscriptionResponse(text=text, duration=None, status="completed")

@router.post("/llm/query", response_model=LlmAudioResponse)
async def llm_query(file: UploadFile = File(...)):
    audio_bytes = await file.read()
    user_text, stt_err = stt.transcribe_bytes(audio_bytes)
    if stt_err:
        fb = tts.synthesize_fallback()
        return LlmAudioResponse(reply_text=settings.FALLBACK_MESSAGE, audio_url=fb or "")

    system_prompt = "You are a concise voice assistant. Answer in under 800 characters."
    full_prompt = f"{system_prompt}\n\nUser said: {user_text}"
    reply_text, llm_err = llm.generate_single_turn(full_prompt)
    if llm_err or not reply_text:
        fb = tts.synthesize_fallback()
        return LlmAudioResponse(reply_text=settings.FALLBACK_MESSAGE, audio_url=fb or "")

    audio_url, tts_err = tts.synthesize(reply_text)
    if tts_err:
        fb = tts.synthesize_fallback()
        return LlmAudioResponse(reply_text=reply_text, audio_url=fb or "")

    return LlmAudioResponse(reply_text=reply_text, audio_url=audio_url)
