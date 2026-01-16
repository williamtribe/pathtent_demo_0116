import os
import uuid
from io import BytesIO
from typing import Dict, List

from fastapi import FastAPI, File, HTTPException, Request, UploadFile
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pypdf import PdfReader
from pdf2image import convert_from_bytes
import pytesseract
import google.generativeai as genai
from dotenv import load_dotenv


MAX_CONTEXT_CHARS = 12000


def get_env(key: str) -> str:
    value = os.getenv(key)
    if not value:
        raise RuntimeError(f"Missing required environment variable: {key}")
    return value


def configure_gemini():
    load_dotenv()
    api_key = get_env("GEMINI_API_KEY")
    genai.configure(api_key=api_key)


def get_model():
    model_name = os.getenv("GEMINI_MODEL", "gemini-1.5-flash-latest")
    return genai.GenerativeModel(model_name=model_name)


def extract_pdf_text(file_bytes: bytes) -> str:
    reader = PdfReader(BytesIO(file_bytes))
    pages_text = []
    for page in reader.pages:
        text = page.extract_text() or ""
        if text.strip():
            pages_text.append(text)
    return "\n\n".join(pages_text).strip()


def ocr_pdf_text(file_bytes: bytes, max_pages: int = 10) -> str:
    images = convert_from_bytes(file_bytes, fmt="png", dpi=200)
    ocr_texts = []
    for index, image in enumerate(images):
        if index >= max_pages:
            break
        text = pytesseract.image_to_string(image, lang="kor+eng")
        if text.strip():
            ocr_texts.append(text)
    return "\n\n".join(ocr_texts).strip()


def trim_context(text: str) -> str:
    if len(text) <= MAX_CONTEXT_CHARS:
        return text
    return text[:MAX_CONTEXT_CHARS] + "\n\n[문서가 길어 일부만 제공됨]"


app = FastAPI()
app.mount("/static", StaticFiles(directory="static"), name="static")
templates = Jinja2Templates(directory="templates")

# In-memory session store: {session_id: {text, summary, history}}
SESSIONS: Dict[str, Dict[str, object]] = {}


@app.on_event("startup")
def on_startup() -> None:
    configure_gemini()


@app.get("/", response_class=HTMLResponse)
def index(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})


@app.get("/health")
def health():
    return {"ok": True}


@app.post("/api/upload")
async def upload_pdf(file: UploadFile = File(...)):
    if not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="PDF 파일만 업로드할 수 있습니다.")

    file_bytes = await file.read()
    if not file_bytes:
        raise HTTPException(status_code=400, detail="빈 파일입니다.")

    extracted_text = extract_pdf_text(file_bytes)
    if not extracted_text:
        try:
            extracted_text = ocr_pdf_text(file_bytes)
        except Exception as exc:
            raise HTTPException(
                status_code=400,
                detail=f"OCR 처리에 실패했습니다: {exc}",
            ) from exc
    if not extracted_text:
        raise HTTPException(status_code=400, detail="PDF에서 텍스트를 추출하지 못했습니다.")

    model = get_model()
    context = trim_context(extracted_text)
    prompt = (
        "너는 특허 명세서를 이해하기 쉽게 설명하는 전문가다. "
        "다음 문서 내용을 한국어로 상세 요약해줘. "
        "1) 핵심 기술 요지 2) 청구항 핵심 3) 주요 구성요소/흐름 "
        "4) 잠재적 차별점/유사점 포인트를 bullet로 정리.\n\n"
        f"[문서]\n{context}"
    )
    try:
        summary_response = model.generate_content(prompt)
        summary_text = (summary_response.text or "").strip()
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"요약 생성에 실패했습니다: {exc}",
        ) from exc

    if not summary_text:
        raise HTTPException(status_code=500, detail="요약 생성에 실패했습니다.")

    session_id = str(uuid.uuid4())
    SESSIONS[session_id] = {
        "text": extracted_text,
        "summary": summary_text,
        "history": [],
    }

    return {
        "session_id": session_id,
        "summary": summary_text,
        "filename": file.filename,
    }


@app.post("/api/chat")
async def chat(payload: Dict[str, str]):
    session_id = payload.get("session_id")
    message = payload.get("message", "").strip()

    if not session_id or session_id not in SESSIONS:
        raise HTTPException(status_code=404, detail="세션을 찾을 수 없습니다.")
    if not message:
        raise HTTPException(status_code=400, detail="메시지가 비어 있습니다.")

    session = SESSIONS[session_id]
    context = trim_context(session["text"])

    system_preamble = (
        "너는 업로드된 특허 PDF를 기반으로 질의응답과 설명을 제공하는 AI다. "
        "반드시 제공된 문서 내용에 근거해 답변하고, 모르면 모른다고 말해라. "
        "답변은 한국어로 간결하지만 구체적으로 작성하라."
    )

    history: List[Dict[str, object]] = session["history"]

    model = get_model()
    chat_session = model.start_chat(history=history)
    user_prompt = (
        f"{system_preamble}\n\n"
        f"[문서]\n{context}\n\n"
        f"[질문]\n{message}"
    )
    try:
        response = chat_session.send_message(user_prompt)
        answer = (response.text or "").strip()
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"응답 생성에 실패했습니다: {exc}",
        ) from exc

    if not answer:
        raise HTTPException(status_code=500, detail="응답 생성에 실패했습니다.")

    history.extend(
        [
            {"role": "user", "parts": [message]},
            {"role": "model", "parts": [answer]},
        ]
    )

    return {"answer": answer}
