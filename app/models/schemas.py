from pydantic import BaseModel

class TtsRequest(BaseModel):
    text: str

class TtsResponse(BaseModel):
    audio_url: str

class TranscriptionResponse(BaseModel):
    text: str
    duration: float | None = None
    status: str

class LlmAudioResponse(BaseModel):
    reply_text: str
    audio_url: str

class AgentChatResponse(BaseModel):
    user_text: str
    reply_text: str
    audio_url: str
