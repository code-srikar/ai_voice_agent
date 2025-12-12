AI Voice Agent - 30 Days of AI Voice Agents Challenge
[

A production-ready conversational AI voice agent built during Murf AI's 30 Days of AI Voice Agents challenge. Speak naturally, and the agent remembers your conversation history across turns using Gemini LLM, AssemblyAI STT, and Murf TTS.

🎯 Features
Full voice conversation pipeline: Mic → STT → LLM (with history) → TTS → Auto-playback

Multi-turn memory: Agent remembers previous exchanges per session

Robust error handling: Graceful fallbacks for STT/LLM/TTS failures ("I'm having trouble...")

Modern UI: Single record button, live chat transcript, auto-listen after replies

Session persistence: Unique session ID in URL, refresh for new conversation

Real-time status: Visual feedback for recording, processing, speaking states

🛠️ Tech Stack
text
Frontend:     Vanilla HTML/CSS/JS + MediaRecorder API
Backend:      FastAPI (Python) + Uvicorn
Speech→Text:  AssemblyAI
LLM:          Google Gemini 2.5 Flash (multi-turn chat)
Text→Speech:  Murf AI (200+ voices)
Storage:      In-memory session history (single worker)
Deployment:   Ready for Vercel/Render (with env vars)
🏗️ Architecture
text
User Speech ──► [MediaRecorder] ──► [FastAPI /agent/chat/{session_id}]
                 │
                 ▼
[AssemblyAI STT] ◄── Audio Blob ── [Fetch POST multipart/form-data]
                 │
                 ▼
[Chat History] ──► [Gemini LLM] ──► [Append Reply to History]
(multi-turn)        │
                    ▼
               [Murf TTS] ──► [Audio URL Response]
                    │
                    ▼
              [Auto-Play] ◄── JSON {user_text, reply_text, audio_url}
                 │
                 └─► [Auto-Record Next Turn on 'ended' event]
🚀 Quick Start
1. Clone & Setup
bash
git clone <your-repo>
cd ai-voice-agent
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate
2. Install Dependencies
bash
pip install fastapi uvicorn jinja2 python-dotenv httpx assemblyai murf google-genai
3. Get API Keys
text
1. Murf AI: https://murf.ai/api → MURF_API_KEY, MURF_VOICE_ID
2. AssemblyAI: https://www.assemblyai.com/dashboard → ASSEMBLYAI_API_KEY  
3. Google Gemini: https://ai.google.dev/gemini-api → GEMINI_API_KEY
4. Environment Variables (.env)
text
MURF_API_KEY=your_murf_api_key_here
MURF_VOICE_ID=en-US-natalie
ASSEMBLYAI_API_KEY=your_assemblyai_api_key_here
GEMINI_API_KEY=your_gemini_api_key_here
5. Run Server
bash
python -m uvicorn main:app --reload
6. Open Browser
text
http://localhost:8000
Usage: Click "Start talking" → Speak → Click again → Hear agent reply → Auto-listens for next turn!

📱 Screenshots
Live Demo	Chat UI	Swagger Docs
🔧 API Endpoints
Endpoint	Purpose	Input	Output
POST /agent/chat/{session_id}	Main conversational pipeline	Audio file	{user_text, reply_text, audio_url}
POST /llm/query	Single-turn LLM	Audio file	{reply_text, audio_url}
POST /tts/echo	Echo your words in Murf voice	Audio file	{transcript, audio_url}
POST /tts	Text → Murf speech	JSON {text}	{audio_url}
Interactive Docs: http://localhost:8000/docs

🧪 Testing Error Handling (Day 11)
Comment out any API key in .env

Restart server

Speak → Agent says fallback: "I'm having trouble connecting..."

All steps (STT/LLM/TTS) have individual fallbacks

🎨 Day 12 UI Features
Single button: Toggles record/stop with pulse animation

Live chat: Shows transcripts as they happen

Status indicators: Dot color + text for connection/recording/speaking

Responsive: Works on mobile/desktop

Session ID: Persistent in URL (?session_id=abc...)

🚀 Deployment
Vercel (Frontend + Serverless)
text
vercel --prod
# Set env vars in Vercel dashboard
Render (Full Backend)
text
render.com → New Web Service → Python
Build: pip install -r requirements.txt
Start: python -m uvicorn main:app
📈 Future Improvements
 Persistent storage (Redis/Postgres for sessions)

 WebSocket streaming (real-time STT/TTS)

 Multi-language support

 Custom voices per session

 Phone number integration (Twilio)

 Analytics dashboard

🙏 Acknowledgments
Built during Murf AI's 30 Days of AI Voice Agents Challenge. Thanks to:

Murf AI for TTS

AssemblyAI for STT

Google Gemini for conversational AI

FastAPI for the rock-solid backend

⭐ Star this repo if it helped you!
📱 Try the live demo: [link-to-deployed-version]
💬 Feedback: Open an issue or DM on LinkedIn

Built with ❤️ by [Your Name] – Full-stack developer from India
Portfolio: [your-portfolio-link] | LinkedIn: [your-linkedin]

License
text
MIT License – Free to use, modify, deploy commercially.
Keep the attribution in the footer if you fork!