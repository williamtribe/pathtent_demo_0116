Pathtent PDF AI Chat

PDF 명세서를 업로드하면 텍스트를 추출해 요약하고, 문서 기반 질의응답을 제공하는 간단한 웹 앱입니다.

Features
- PDF 업로드 -> 자동 요약 생성
- 요약 완료 시 챗봇 패널 자동 오픈
- 문서 기반 질의응답

Requirements
- Python 3.10+
- Gemini API 키

Setup
1) 가상환경 생성 및 의존성 설치
   python -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt

2) 환경변수 설정
   cp .env.example .env
   GEMINI_API_KEY 값 입력
   필요 시 GEMINI_MODEL 변경 (기본: gemini-1.5-flash-latest)

Run
1) 로컬 서버 실행
   uvicorn app:app --reload

2) 브라우저에서 접속
   http://127.0.0.1:8000

Deploy (Render)
1) 이 저장소를 Render에 연결합니다.
2) `render.yaml`을 사용해 Web Service 생성합니다.
3) 환경변수 설정:
   - GEMINI_API_KEY: 필수
   - GEMINI_MODEL: 선택 (기본값 gemini-1.5-flash-latest)
4) Deploy 후 제공된 URL로 접속합니다.

Notes
- 세션/대화는 메모리에만 저장되므로 서버 재시작 시 초기화됩니다.
- 긴 PDF는 일부 텍스트만 사용해 요약/응답합니다.
- 스캔 PDF는 OCR이 필요합니다. macOS 기준: `brew install poppler tesseract`
