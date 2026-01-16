const dropzone = document.getElementById("dropzone");
const fileInput = document.getElementById("file-input");
const statusEl = document.getElementById("status");
const preview = document.getElementById("pdf-preview");
const filenameEl = document.getElementById("filename");
const summaryPill = document.getElementById("summary-pill");
const chatPanel = document.getElementById("chat-panel");
const chat = document.getElementById("chat");
const chatForm = document.getElementById("chat-form");
const chatMessage = document.getElementById("chat-message");

let sessionId = null;

function setStatus(text) {
  statusEl.textContent = text;
}

function addMessage(text, role = "bot") {
  const messageEl = document.createElement("div");
  messageEl.className = `message ${role}`;
  messageEl.textContent = text;
  chat.appendChild(messageEl);
  chat.scrollTop = chat.scrollHeight;
}

function enableChat() {
  chatPanel.classList.add("active");
}

async function uploadFile(file) {
  const url = URL.createObjectURL(file);
  preview.src = url;
  filenameEl.textContent = file.name;
  summaryPill.textContent = "요약 생성 중";
  setStatus("업로드 및 분석 중...");

  const formData = new FormData();
  formData.append("file", file);

  try {
    const response = await fetch("/api/upload", {
      method: "POST",
      body: formData,
    });

    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.detail || "업로드 실패");
    }

    const data = await response.json();
    sessionId = data.session_id;
    summaryPill.textContent = "요약 완료";
    setStatus("분석 완료");
    enableChat();
    chat.innerHTML = "";
    addMessage("업로드한 명세서의 요약입니다:");
    addMessage(data.summary, "bot");
  } catch (error) {
    summaryPill.textContent = "요약 실패";
    setStatus(`오류: ${error.message}`);
  }
}

fileInput.addEventListener("change", (event) => {
  const file = event.target.files[0];
  if (!file) return;
  if (file.type !== "application/pdf") {
    setStatus("PDF 파일만 가능합니다.");
    return;
  }
  uploadFile(file);
});

dropzone.addEventListener("dragover", (event) => {
  event.preventDefault();
  dropzone.classList.add("active");
});

dropzone.addEventListener("dragleave", () => {
  dropzone.classList.remove("active");
});

dropzone.addEventListener("drop", (event) => {
  event.preventDefault();
  dropzone.classList.remove("active");
  const file = event.dataTransfer.files[0];
  if (!file) return;
  if (file.type !== "application/pdf") {
    setStatus("PDF 파일만 가능합니다.");
    return;
  }
  fileInput.files = event.dataTransfer.files;
  uploadFile(file);
});

chatForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const message = chatMessage.value.trim();
  if (!message) return;
  if (!sessionId) {
    addMessage("먼저 PDF를 업로드해 주세요.", "bot");
    return;
  }

  addMessage(message, "user");
  chatMessage.value = "";

  try {
    const response = await fetch("/api/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ session_id: sessionId, message }),
    });

    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.detail || "응답 실패");
    }

    const data = await response.json();
    addMessage(data.answer, "bot");
  } catch (error) {
    addMessage(`오류: ${error.message}`, "bot");
  }
});
