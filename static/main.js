document.addEventListener("DOMContentLoaded", () => {
  const API_BASE = "http://localhost:8000";

  // ----- Session id handling -----
  function getOrCreateSessionId() {
    const url = new URL(window.location.href);
    let sid = url.searchParams.get("session_id");
    if (!sid) {
      sid = crypto.randomUUID ? crypto.randomUUID() : `session-${Date.now()}`;
      url.searchParams.set("session_id", sid);
      window.history.replaceState({}, "", url.toString());
    }
    return sid;
  }

  const SESSION_ID = getOrCreateSessionId();

  // ----- UI elements -----
  const convoEl = document.getElementById("conversation");
  const recordBtn = document.getElementById("record-btn");
  const recordLabel = document.getElementById("record-label");
  const statusText = document.getElementById("status-text");
  const statusDot = document.getElementById("status-dot");
  const sessionLabel = document.getElementById("session-label");
  const audioEl = document.getElementById("agent-audio");

  const FALLBACK_TEXT =
    "I'm having trouble connecting right now. Please try again in a bit.";

  sessionLabel.textContent = `Session: ${SESSION_ID.slice(0, 8)}…`;

  // ----- Conversation helpers -----
  function appendMessage(role, text) {
    const wrapper = document.createElement("div");
    wrapper.className = "message";

    const roleEl = document.createElement("div");
    roleEl.className = "message-role";
    roleEl.textContent = role === "user" ? "You" : "Agent";

    const bubble = document.createElement("div");
    bubble.className =
      "bubble " + (role === "user" ? "bubble-user" : "bubble-agent");
    bubble.textContent = text;

    wrapper.appendChild(roleEl);
    wrapper.appendChild(bubble);

    convoEl.appendChild(wrapper);
    convoEl.scrollTop = convoEl.scrollHeight;
  }

  function setStatus(text, error = false) {
    statusText.textContent = text;
    if (error) {
      statusDot.classList.add("error");
    } else {
      statusDot.classList.remove("error");
    }
  }

  // ----- Recording logic -----
  let mediaRecorder = null;
  let chunks = [];
  let isRecording = false;
  let autoMode = false; // auto-continue conversations

  async function initMedia() {
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      setStatus("Microphone not supported in this browser.", true);
      throw new Error("getUserMedia not supported");
    }
    const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    mediaRecorder = new MediaRecorder(stream);

    mediaRecorder.ondataavailable = (event) => {
      if (event.data && event.data.size > 0) {
        chunks.push(event.data);
      }
    };

    mediaRecorder.onstop = async () => {
      const blob = new Blob(chunks, { type: "audio/webm" });
      chunks = [];
      isRecording = false;
      recordBtn.classList.remove("recording");
      recordLabel.textContent = "Processing…";
      setStatus("Sending audio to agent...");

      try {
        const formData = new FormData();
        formData.append("file", blob, "agent-message.webm");

        const resp = await fetch(`${API_BASE}/agent/chat/${SESSION_ID}`, {
          method: "POST",
          body: formData,
        });

        if (!resp.ok) {
          const errText = await resp.text();
          console.error("Agent chat HTTP error:", errText);
          setStatus("Server error. Playing fallback if available.", true);
          return;
        }

        const data = await resp.json();
        const userText = data.user_text || "(unrecognized speech)";
        const replyText = data.reply_text || "";
        const audioUrl = data.audio_url || "";

        // Show actual transcript instead of "(voice message)"
        appendMessage("user", userText);
        appendMessage("model", replyText || "(no reply text)");

        if (!audioUrl) {
          setStatus("Agent reply (text only). No audio URL.", true);
          recordLabel.textContent = "Start talking";
          return;
        }

        if (replyText.startsWith("I'm having trouble")) {
          setStatus("Error occurred. Playing fallback message.", true);
        } else {
          setStatus("Agent is speaking…");
        }

        audioEl.src = audioUrl;
        await audioEl.play().catch(() => {});
      } catch (err) {
        console.error("Agent chat JS error:", err);
        setStatus("Network error. Please check your connection.", true);
      } finally {
        if (!autoMode) {
          recordLabel.textContent = "Start talking";
        }
      }
    };
  }

  async function startRecording(manual = true) {
    try {
      if (!mediaRecorder) {
        await initMedia();
      }
      if (!mediaRecorder) return;

      chunks = [];
      mediaRecorder.start();
      isRecording = true;
      recordBtn.classList.add("recording");
      recordLabel.textContent = manual ? "Stop talking" : "Listening…";
      setStatus("Listening…");
    } catch (err) {
      console.error("Error starting recording:", err);
      setStatus("Error starting recording.", true);
    }
  }

  function stopRecording() {
    if (mediaRecorder && mediaRecorder.state === "recording") {
      mediaRecorder.stop();
    }
  }

  // ----- Record button behavior -----
  recordBtn.addEventListener("click", () => {
    if (!isRecording) {
      autoMode = false;
      startRecording(true);
    } else {
      autoMode = false;
      stopRecording();
    }
  });

  // ----- Auto-record next turn when agent finishes speaking -----
  audioEl.addEventListener("ended", async () => {
    autoMode = true;
    setStatus("You can speak now (auto next turn)...");
    await startRecording(false);
  });

  // Initial state
  setStatus("Ready. Tap to start talking.");
});
