import os
from typing import Dict, List, Optional

from fastapi import FastAPI, Request, UploadFile, File, Path
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from dotenv import load_dotenv
import httpx

import assemblyai as aai              # STT[web:132][web:135]
from murf import Murf                 # Murf TTS SDK[web:149][web:151]
from google import genai              # Gemini SDK[web:188][web:191]

# ---------- Load env & global clients ----------

load_dotenv()

MURF_API_KEY = os.getenv("MURF_API_KEY")
MURF_VOICE_ID = os.getenv("MURF_VOICE_ID", "en-US-natalie")
MURF_TTS_URL = "https://api.murf.ai/v1/speech/generate"

ASSEMBLYAI_API_KEY = os.getenv("ASSEMBLYAI_API_KEY")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

FALLBACK_MESSAGE = "I'm having trouble connecting right now. Please try again in a bit."

# AssemblyAI
aai.settings.api_key = ASSEMBLYAI_API_KEY
transcriber = aai.Transcriber()

# Murf
murf_client = Murf(api_key=MURF_API_KEY)

# Gemini
gemini_client = genai.Client(api_key=GEMINI_API_KEY) if GEMINI_API_KEY else None
GEMINI_MODEL = "gemini-2.5-flash"  # text-capable model[web:188][web:209]

# Chat history: session_id -> list[{"role": "user"|"model", "content": str}]
CHAT_HISTORY: Dict[str, List[Dict[str, str]]] = {}
MAX_HISTORY_CHARS = 4000  # simple trim limit[web:225]

# ---------- FastAPI app setup ----------

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.mount("/static", StaticFiles(directory="static"), name="static")
templates = Jinja2Templates(directory="templates")

UPLOAD_DIR = "uploads"
os.makedirs(UPLOAD_DIR, exist_ok=True)

# ---------- Helpers: chat history ----------

def get_session_history(session_id: str) -> List[Dict[str, str]]:
    return CHAT_HISTORY.get(session_id, [])


def append_message(session_id: str, role: str, content: str) -> None:
    if session_id not in CHAT_HISTORY:
        CHAT_HISTORY[session_id] = []
    CHAT_HISTORY[session_id].append({"role": role, "content": content})

    # Trim by total chars (keep recent)[web:225]
    total = 0
    trimmed: List[Dict[str, str]] = []
    for msg in reversed(CHAT_HISTORY[session_id]):
        length = len(msg["content"])
        if total + length > MAX_HISTORY_CHARS:
            break
        trimmed.append(msg)
        total += length
    CHAT_HISTORY[session_id] = list(reversed(trimmed))


def build_gemini_contents(session_id: str, user_text: str) -> List[Dict]:
    history = get_session_history(session_id)
    contents: List[Dict] = []

    for msg in history:
        contents.append(
            {
                "role": msg["role"],      # "user" or "model"[web:188][web:225]
                "parts": [{"text": msg["content"]}],
            }
        )

    contents.append(
        {
            "role": "user",
            "parts": [{"text": user_text}],
        }
    )

    return contents


async def generate_fallback_audio() -> Optional[str]:
    """
    Generate fallback audio via Murf, or return None on failure.
    """
    if not MURF_API_KEY:
        return None
    try:
        tts_result = murf_client.text_to_speech.generate(
            format="MP3",
            sample_rate=44100.0,
            text=FALLBACK_MESSAGE[:3000],
            voice_id=MURF_VOICE_ID,
        )
        return getattr(tts_result, "audio_url", None) or getattr(tts_result, "url", None)
    except Exception:
        return None

# ---------- Models ----------

class TtsRequest(BaseModel):
    text: str

class LlmAudioResponse(BaseModel):
    reply_text: str
    audio_url: str

class AgentChatResponse(BaseModel):
    user_text: str
    reply_text: str
    audio_url: str

# ---------- Routes ----------

# Day 1: index
@app.get("/", response_class=HTMLResponse)
async def read_root(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})

# Day 2: Text -> Murf TTS (kept for completeness; now less used)
@app.post("/tts")
async def tts_endpoint(body: TtsRequest):
    if not MURF_API_KEY:
        return JSONResponse(status_code=500, content={"error": "MURF_API_KEY not set"})

    payload = {
        "text": body.text,
        "voice_id": MURF_VOICE_ID,
        "format": "MP3",
        "sample_rate": 44100.0,
    }

    headers = {
        "accept": "application/json",
        "content-type": "application/json",
        "api-key": MURF_API_KEY,  # note: api-key with dash[web:55]
    }

    async with httpx.AsyncClient() as client:
        resp = await client.post(MURF_TTS_URL, json=payload, headers=headers)

    data = resp.json()
    audio_url = (
        data.get("audio_url")
        or data.get("url")
        or data.get("audioFile")
        or data.get("audio_file")
    )
    if not audio_url:
        return JSONResponse(
            status_code=500,
            content={"error": "No audio URL in Murf response", "raw": data},
        )
    return {"audio_url": audio_url}

# Day 5: upload audio (still available)
@app.post("/upload-audio")
async def upload_audio(file: UploadFile = File(...)):
    file_path = os.path.join(UPLOAD_DIR, file.filename)
    size = 0
    with open(file_path, "wb") as buffer:
        while True:
            chunk = await file.read(1024 * 1024)
            if not chunk:
                break
            size += len(chunk)
            buffer.write(chunk)
    return {"filename": file.filename, "content_type": file.content_type, "size_bytes": size}[web:112][web:113]

# Day 6: STT endpoint (transcribe file)
@app.post("/transcribe/file")
async def transcribe_file(file: UploadFile = File(...)):
    if not ASSEMBLYAI_API_KEY:
        return JSONResponse(status_code=500, content={"error": "ASSEMBLYAI_API_KEY not set"})

    data = await file.read()
    try:
        transcript = transcriber.transcribe(data)  # binary data[web:132][web:139]
        if transcript.error:
            return JSONResponse(status_code=500, content={"error": transcript.error})
        return {
            "text": transcript.text,
            "duration": getattr(transcript, "audio_duration", None),
            "status": transcript.status,
        }
    except Exception as e:
        return JSONResponse(status_code=500, content={"error": str(e)})

# Day 7: Echo Bot v2 (audio -> STT -> Murf TTS of transcript)
@app.post("/tts/echo")
async def tts_echo(file: UploadFile = File(...)):
    if not ASSEMBLYAI_API_KEY or not MURF_API_KEY:
        fb_url = await generate_fallback_audio()
        return {
            "audio_url": fb_url or "",
            "transcript": FALLBACK_MESSAGE,
        }

    audio_bytes = await file.read()

    try:
        transcript = transcriber.transcribe(audio_bytes)
        if transcript.error:
            fb_url = await generate_fallback_audio()
            return {"audio_url": fb_url or "", "transcript": FALLBACK_MESSAGE}

        text = (transcript.text or "").strip()
        if not text:
            fb_url = await generate_fallback_audio()
            return {"audio_url": fb_url or "", "transcript": FALLBACK_MESSAGE}

        tts_result = murf_client.text_to_speech.generate(
            format="MP3",
            sample_rate=44100.0,
            text=text[:3000],
            voice_id=MURF_VOICE_ID,
        )
        audio_url = getattr(tts_result, "audio_url", None) or getattr(tts_result, "url", None)
        if not audio_url:
            fb_url = await generate_fallback_audio()
            return {"audio_url": fb_url or "", "transcript": text}

        return {"audio_url": audio_url, "transcript": text}
    except Exception as e:
        fb_url = await generate_fallback_audio()
        return {"audio_url": fb_url or "", "transcript": FALLBACK_MESSAGE}

# Day 9: single-turn LLM pipeline (audio -> STT -> Gemini -> Murf)
@app.post("/llm/query", response_model=LlmAudioResponse)
async def llm_query(file: UploadFile = File(...)):
    if not ASSEMBLYAI_API_KEY or not gemini_client or not MURF_API_KEY:
        fb_url = await generate_fallback_audio()
        return LlmAudioResponse(reply_text=FALLBACK_MESSAGE, audio_url=fb_url or "")

    audio_bytes = await file.read()

    try:
        # STT
        transcript = transcriber.transcribe(audio_bytes)
        if transcript.error:
            fb_url = await generate_fallback_audio()
            return LlmAudioResponse(reply_text=FALLBACK_MESSAGE, audio_url=fb_url or "")

        user_text = (transcript.text or "").strip()
        if not user_text:
            fb_url = await generate_fallback_audio()
            return LlmAudioResponse(reply_text=FALLBACK_MESSAGE, audio_url=fb_url or "")

        # LLM (no history, single turn)[web:188][web:189]
        system_prompt = (
            "You are a concise voice assistant. Answer in under 800 characters."
        )
        full_prompt = f"{system_prompt}\n\nUser said: {user_text}"

        gemini_resp = gemini_client.models.generate_content(
            model=GEMINI_MODEL,
            contents=full_prompt,
            # config={"generation_config": {"max_output_tokens": 512}},
        )
        reply_text = getattr(gemini_resp, "text", "") or ""
        reply_text = reply_text.strip()

        if not reply_text:
            fb_url = await generate_fallback_audio()
            return LlmAudioResponse(reply_text=FALLBACK_MESSAGE, audio_url=fb_url or "")

        if len(reply_text) > 3000:
            reply_text = reply_text[:3000]  # Murf char limit[web:216][web:218]

        # TTS
        tts_result = murf_client.text_to_speech.generate(
            format="MP3",
            sample_rate=44100.0,
            text=reply_text,
            voice_id=MURF_VOICE_ID,
        )
        audio_url = getattr(tts_result, "audio_url", None) or getattr(tts_result, "url", None)
        if not audio_url:
            fb_url = await generate_fallback_audio()
            return LlmAudioResponse(reply_text=reply_text, audio_url=fb_url or "")

        return LlmAudioResponse(reply_text=reply_text, audio_url=audio_url)
    except Exception as e:
        fb_url = await generate_fallback_audio()
        return LlmAudioResponse(reply_text=FALLBACK_MESSAGE, audio_url=fb_url or "")

# Day 10–11: full conversational agent with chat history + robust error handling
@app.post("/agent/chat/{session_id}", response_model=AgentChatResponse)
async def agent_chat(
    session_id: str = Path(...),
    file: UploadFile = File(...),
):
    if not ASSEMBLYAI_API_KEY or not gemini_client or not MURF_API_KEY:
        fb_url = await generate_fallback_audio()
        return AgentChatResponse(user_text=user_text,reply_text=FALLBACK_MESSAGE, audio_url=fb_url or "")

    audio_bytes = await file.read()

    try:
        # ----- 1) STT -----
        try:
            transcript = transcriber.transcribe(audio_bytes)
            if transcript.error:
                raise RuntimeError(f"Transcription error: {transcript.error}")
            user_text = (transcript.text or "").strip()
            if not user_text:
                raise RuntimeError("No text detected in audio.")
        except Exception as stt_err:
            print("STT error:", stt_err)
            fb_url = await generate_fallback_audio()
            return AgentChatResponse(
                user_text="",
                reply_text="I couldn't hear you clearly. Please try again.",
                audio_url=fb_url or "",
            )


        append_message(session_id, "user", user_text)

        # ----- 2) LLM with history -----
        try:
            contents = build_gemini_contents(session_id, user_text)
            gemini_resp = gemini_client.models.generate_content(
                model=GEMINI_MODEL,
                contents=contents,
                # config={"generation_config": {"max_output_tokens": 512}},
            )  # multi-turn[web:188][web:225]
            reply_text = getattr(gemini_resp, "text", "") or ""
            reply_text = reply_text.strip()
            if not reply_text:
                raise RuntimeError("Empty reply from LLM.")
        except Exception as llm_err:
            print("LLM error:", llm_err)
            fb_url = await generate_fallback_audio()
            return AgentChatResponse(user_text="",reply_text=FALLBACK_MESSAGE, audio_url=fb_url or "")

        append_message(session_id, "model", reply_text)

        if len(reply_text) > 3000:
            reply_text = reply_text[:3000]  # Murf char limit[web:216][web:218]

        # ----- 3) TTS -----
        try:
            tts_result = murf_client.text_to_speech.generate(
                format="MP3",
                sample_rate=44100.0,
                text=reply_text,
                voice_id=MURF_VOICE_ID,
            )
            audio_url = getattr(tts_result, "audio_url", None) or getattr(tts_result, "url", None) or getattr(tts_result, "audio_file", None) or getattr(tts_result, "audioFile", None)
            if not audio_url:
                raise RuntimeError("Murf did not return audio URL.")
        except Exception as tts_err:
            print("TTS error:", tts_err)
            fb_url = await generate_fallback_audio()
            return AgentChatResponse(user_text="",reply_text=FALLBACK_MESSAGE, audio_url=fb_url or "")

        return AgentChatResponse(user_text="",reply_text=reply_text, audio_url=audio_url)
    except Exception as e:
        print("Unexpected error in /agent/chat:", e)
        fb_url = await generate_fallback_audio()
        return AgentChatResponse(user_text="",reply_text=FALLBACK_MESSAGE, audio_url=fb_url or "")

# ---------- Run (local) ----------

if __name__ == "__main__":
    import uvicorn

    uvicorn.run("main:app", host="127.0.0.1", port=8000, reload=True)
