# LegalEase

A comprehensive legal assistance platform powered by AI, combining document scanning, legal AI chat, and lawyer matching services.

## Project Structure

```
LegalEase/
├── backend_fastapi/      # FastAPI backend (GPT‑4o + RAG + Azure TTS)
│   ├── services/         # OCR, LLM, TTS services
│   ├── main.py           # FastAPI application entrypoint
│   ├── requirements.txt  # Python dependencies
│   └── .env.example      # FastAPI backend env template
│
├── frontend/             # React + Vite application
│   ├── src/
│   │   ├── components/  # React components
│   │   ├── pages/       # Page components
│   │   ├── config/      # Configuration files (Firebase)
│   │   ├── context/     # React context (Auth)
│   │   └── utils/       # Utility functions
│   ├── public/          # Static assets
│   ├── vite.config.js   # Vite configuration
│   └── package.json     # Frontend dependencies
│
└── README.md            # This file
```

## Prerequisites

- **Python** 3.8+ (for the FastAPI backend)
- **OpenAI API Key** (GPT‑4o chat + document summarisation)
- **Azure Speech (TTS) Key + Region** (for text‑to‑speech)
- **Firebase** credentials (for authentication)

## Installation

### 1. FastAPI Backend Setup (recommended)

```bash
cd backend_fastapi
python -m venv venv
venv\Scripts\activate  # Windows
pip install -r requirements.txt
cp .env.example .env   # Configure OpenAI + Azure TTS keys
cd ..
python -m uvicorn backend_fastapi.main:app --port 4000
```

FastAPI backend runs on: `http://localhost:4000`

### 2. Legacy Node Backend (optional)

```bash
cd backend
npm install
cp .env.example .env  # Configure your API keys
npm start
```

Node backend runs on: `http://localhost:3001`

### 3. Frontend Setup

```bash
cd frontend
npm install
npm run dev
```

Frontend runs on: `http://localhost:5173` (Vite default)

## Development

### Running Frontend + FastAPI Backend

**Separate terminals**
```bash
# Terminal 1: FastAPI backend
cd backend_fastapi
venv\Scripts\activate
python -m uvicorn backend_fastapi.main:app --port 4000

# Terminal 2: Frontend
cd frontend && npm run dev
```

## Key Features

- **Smart Scanner**: Upload legal documents (PDF/Images) for OCR + AI analysis
- **AI Legal Chat**: Ask legal questions powered by GPT‑4o + RAG (FastAPI backend)
- **Text-to-Speech**: Generate audio summaries using Azure Speech (Text‑to‑Speech)
- **User Authentication**: Firebase-based user authentication
- **Lawyer Matching**: Find and connect with legal professionals

## Environment Variables

### Legacy Node Backend (.env)
```
GEMINI_API_KEY=your_gemini_key
CHAT_API_KEY=your_gemini_key
SCAN_API_KEY=your_gemini_key
ELEVEN_LABS_API_KEY=your_elevenlabs_key
PORT=3001
```

### FastAPI Backend (.env)
Located in `backend_fastapi/.env` (copy from `.env.example`):

```
PORT=4000

OPENAI_API_KEY=your_openai_key

AZURE_TTS_KEY=your_azure_speech_key
AZURE_TTS_REGION=your_azure_region   # e.g. centralindia
```

### Frontend (.env)
```
VITE_FIREBASE_API_KEY=your_firebase_key
VITE_FIREBASE_AUTH_DOMAIN=your_auth_domain
VITE_FIREBASE_PROJECT_ID=your_project_id
VITE_FIREBASE_STORAGE_BUCKET=your_storage_bucket
VITE_FIREBASE_MESSAGING_SENDER_ID=your_sender_id
VITE_FIREBASE_APP_ID=your_app_id
```

## API Endpoints

### Chat API
- `POST /api/chat` - Send a message for legal advice

### Scan API
- `POST /api/scan` - Upload and scan a document

### Health Check
- `GET /api/health` - Server status

## Technologies Used

### Backend
- Express.js
- Google Generative AI (Gemini)
- Tesseract.js (OCR)
- Multer (File uploads)
- CORS

### Frontend
- React 19
- Vite
- React Router
- Firebase
- Tailwind CSS
- Framer Motion

## Contributing

Guidelines for contributing to LegalEase coming soon.

## License

MIT
