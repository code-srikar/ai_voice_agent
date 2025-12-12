from fastapi import APIRouter, WebSocket, WebSocketDisconnect
import os
import json
import asyncio
from datetime import datetime
import assemblyai as aai
from google import genai
import websockets

from app.core.config import get_settings
from app.core.logging import logger

router = APIRouter(tags=["streaming"])
settings = get_settings()

# Shared AssemblyAI + Gemini clients
aai.settings.api_key = settings.ASSEMBLYAI_API_KEY
gemini_client = genai.Client(api_key=settings.GEMINI_API_KEY) if settings.GEMINI_API_KEY else None

UPLOAD_STREAM_DIR = "uploads_stream"
os.makedirs(UPLOAD_STREAM_DIR, exist_ok=True)

# ---------- Day 15: basic echo WS ----------

@router.websocket("/ws")
async def websocket_echo(websocket: WebSocket):
    await websocket.accept()
    try:
        while True:
            data = await websocket.receive_text()
            await websocket.send_text(f"Echo: {data}")
    except WebSocketDisconnect:
        pass

# ---------- Day 16: stream audio -> file ----------

@router.websocket("/ws/audio")
async def websocket_audio_to_file(websocket: WebSocket):
    await websocket.accept()

    ts = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
    filename = f"stream_{ts}.webm"
    file_path = os.path.join(UPLOAD_STREAM_DIR, filename)

    with open(file_path, "wb") as f:
        try:
            while True:
                msg = await websocket.receive()
                if "bytes" in msg and msg["bytes"] is not None:
                    f.write(msg["bytes"])
                elif "text" in msg and msg["text"] == "END":
                    break
        except WebSocketDisconnect:
            pass

# ---------- Days 17–20: streaming STT + LLM + Murf WS ----------

@router.websocket("/ws/audio-stream")
async def audio_stream(websocket: WebSocket):
    """
    WebSocket for streaming audio from browser to AssemblyAI,
    then Gemini streaming, then Murf WS TTS:
    - Day 17: print transcripts
    - Day 18: turn detection -> notify client at turn end
    - Day 19: stream LLM response
    - Day 20: send LLM text to Murf WS, print base64 audio
    """
    await websocket.accept()

    if not settings.ASSEMBLYAI_API_KEY:
        await websocket.send_text(
            json.dumps({"type": "error", "message": "ASSEMBLYAI_API_KEY not set"})
        )
        await websocket.close()
        return

    if not settings.GEMINI_API_KEY:
        await websocket.send_text(
            json.dumps({"type": "error", "message": "GEMINI_API_KEY not set"})
        )
        await websocket.close()
        return

    # AssemblyAI streaming with turn detection[web:269][web:266]
    stream = aai.RealtimeTranscriber(
        sample_rate=16000,
        encoding=aai.AudioEncoding.pcm_s16le,
        config=aai.RealtimeTranscriptionConfig(
            enable_turn_detection=True,
        ),
    )

    @stream.on("transcript")
    def on_transcript(transcript: aai.StreamTranscript):
        if not transcript.text:
            return
        if transcript.message_type == "partial":
            logger.info("[PARTIAL] %s", transcript.text)
        else:
            logger.info("[FINAL]   %s", transcript.text)

    @stream.on("turn")
    def on_turn(turn: aai.Turn):
        final_text = (turn.text or "").strip()
        if not final_text:
            return

        logger.info("[TURN END] %s", final_text)

        # Notify client (Day 18)[web:269]
        async def notify_client():
            payload = {"type": "turn_end", "text": final_text}
            try:
                await websocket.send_text(json.dumps(payload))
            except Exception as e:
                logger.warning("Failed to send turn_end to client: %s", e)

        asyncio.create_task(notify_client())

        # Handle LLM streaming + Murf WS (Days 19–20)
        async def handle_llm_and_murf():
            # Day 19: Gemini streaming[web:245][web:188]
            try:
                system_prompt = (
                    "You are a concise assistant. Answer in under 800 characters."
                )
                prompt = f"{system_prompt}\n\nUser said: {final_text}"

                response_stream = gemini_client.models.stream_generate_content(
                    model=settings.GEMINI_MODEL,
                    contents=prompt,
                )

                llm_text = ""
                for chunk in response_stream:
                    piece = getattr(chunk, "text", "") or ""
                    if piece:
                        llm_text += piece
                        print("[LLM STREAM CHUNK]", repr(piece))
                print("[LLM STREAM COMPLETE]", llm_text)
            except Exception as e:
                logger.exception("Error during Gemini streaming")
                return

            # Day 20: send LLM text to Murf via WebSocket and print base64 audio[web:73][web:55]
            if not settings.MURF_API_KEY:
                logger.error("MURF_API_KEY not set; skipping Murf websocket")
                return

            try:
                async with websockets.connect(
                    settings.MURF_WS_URL,
                    extra_headers={"api-key": settings.MURF_API_KEY},
                ) as murf_ws:
                    init_payload = {
                        "context_id": settings.MURF_CONTEXT_ID,
                        "voice_id": settings.MURF_VOICE_ID,
                        "format": "MP3",
                        "sample_rate": 44100.0,
                        "text": llm_text[:3000],
                    }
                    await murf_ws.send(json.dumps(init_payload))

                    async for msg in murf_ws:
                        try:
                            data = json.loads(msg)
                        except json.JSONDecodeError:
                            print("[MURF WS RAW]", msg)
                            continue

                        audio_b64 = (
                            data.get("audio_base64")
                            or data.get("audio_chunk")
                            or data.get("audio")
                        )
                        if audio_b64:
                            print(
                                "[MURF AUDIO BASE64 CHUNK]",
                                audio_b64[:80] + "...",
                            )
                        if data.get("event") in ("completed", "end", "done"):
                            print("[MURF STREAM COMPLETE]")
                            break
            except Exception as e:
                logger.exception("Error during Murf WebSocket TTS")

        asyncio.create_task(handle_llm_and_murf())

    try:
        await stream.connect()
        while True:
            msg = await websocket.receive()
            if "bytes" in msg and msg["bytes"] is not None:
                await stream.send_audio(msg["bytes"])
            elif "text" in msg and msg["text"] == "END":
                break
    except WebSocketDisconnect:
        pass
    finally:
        await stream.close()
        await websocket.close()
