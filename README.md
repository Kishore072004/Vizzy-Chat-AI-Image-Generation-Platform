<div align="center">

# Vizzy Chat

**A conversational AI visual studio for text-to-image generation, photo style remixing, and prompt refinement.**

[![FastAPI](https://img.shields.io/badge/FastAPI-0.104-009688?style=flat-square&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React](https://img.shields.io/badge/React-19-61DAFB?style=flat-square&logo=react&logoColor=black)](https://react.dev/)
[![Vite](https://img.shields.io/badge/Vite-8-646CFF?style=flat-square&logo=vite&logoColor=white)](https://vitejs.dev/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-SQLAlchemy-4169E1?style=flat-square&logo=postgresql&logoColor=white)](https://www.postgresql.org/)
[![OpenCV](https://img.shields.io/badge/OpenCV-Image%20Remix-5C3EE8?style=flat-square&logo=opencv&logoColor=white)](https://opencv.org/)

<br />

<img src="docs/screenshots/studio-overview.jpg" alt="Vizzy Chat Studio Overview" width="100%" />

</div>

---

## Overview

Vizzy Chat pairs a split-pane React studio with a FastAPI backend to generate images from prompts, transform uploaded photos across artistic styles, and maintain per-user session history.

- **Text to Image** — Generates 1024×1024 images using Stability AI SDXL (when credits are available) with automatic rate-limit-aware fallback to Pollinations.
- **Image Remix (Image-to-Image)** — Applies OpenCV, NumPy, and Pillow style pipelines (`Realistic`, `Artistic`, `Cartoon`, `Abstract`, `Vintage`, `Portrait`) alongside prompt-aware color grading and effects (`sketch`, `watercolor`, `cyberpunk/neon`, `black & white`, `sepia`, `sunset`, `winter`, `pixel`).
- **Magic Prompt & AI Chat** — Enhances rough prompts and answers creative questions via Gemini or OpenRouter, with a built-in rule-based fallback.
- **Home & Business Modes** — Switches prompt presets and generation cues between personal creative work and commercial product visuals.
- **Persistent Sessions & Gallery** — Stores user accounts, chat threads, and generated artwork paths in PostgreSQL (with automatic SQLite fallback).

---

## Interface Gallery

<table>
  <tr>
    <td width="50%" align="center">
      <strong>Image Remix Input</strong><br /><br />
      <img src="docs/screenshots/image-remix.jpg" alt="Image Remix Panel" width="100%" />
    </td>
    <td width="50%" align="center">
      <strong>Image-to-Image Art Output</strong><br /><br />
      <img src="docs/screenshots/image-remix-result.jpg" alt="Image-to-Image Art Output" width="100%" />
    </td>
  </tr>
  <tr>
    <td width="50%" align="center">
      <strong>Artwork Lightbox &amp; Prompt Inspector</strong><br /><br />
      <img src="docs/screenshots/artwork-lightbox.jpg" alt="Artwork Lightbox" width="100%" />
    </td>
    <td width="50%" align="center">
      <strong>Empty Studio &amp; Onboarding Canvas</strong><br /><br />
      <img src="docs/screenshots/welcome-canvas.jpg" alt="Welcome Canvas" width="100%" />
    </td>
  </tr>
  <tr>
    <td colspan="2" align="center">
      <strong>Authentication &amp; Instant Demo Login</strong><br /><br />
      <img src="docs/screenshots/auth-modal.jpg" alt="Authentication Modal" width="60%" />
    </td>
  </tr>
</table>

---

## Style & Remix Capabilities

| Style | Text-to-Image Direction | Image-to-Image Pipeline |
| :--- | :--- | :--- |
| **Realistic** | Photorealistic lighting and 35mm texture | LAB-space CLAHE contrast + detail enhancement |
| **Artistic** | Painterly oil-on-canvas composition | OpenCV non-photorealistic stylization (`cv2.stylization`) |
| **Cartoon** | Stylized animated feature look | Bilateral smoothing, K-means cel shading, adaptive ink outlines |
| **Abstract** | Bold geometric high-contrast artwork | Edge-preserving filter, 6-color quantization, Canny contours |
| **Vintage** | 1970s retro film balance | Warm channel curve grading, film grain, radial vignette |
| **Portrait** | Studio lens depth and rim lighting | Foreground detail enhancement + radial bokeh background blur |

Prompt keywords in **Image Remix** (such as `pencil sketch`, `watercolor`, `cyberpunk`, `neon`, `black and white`, `sepia`, `sunset`, `winter`, `pixel`, `dreamy`, `mirror`) layer directly on top of the selected style.

---

## Architecture & Project Structure

```text
vizzy_chat_1/
├── main.py                 # FastAPI app, generation pipelines, LLM & auth routes
├── database.py             # SQLAlchemy models (User, ChatSession, ChatMessage) & DB setup
├── auth.py                 # JWT token creation/verification and bcrypt password hashing
├── schemas.py              # Pydantic request/response schemas
├── requirements.txt        # Python dependencies
├── docs/
│   └── screenshots/        # Application screenshots used in README
└── frontend/
    ├── index.html
    ├── vite.config.js      # Dev proxy for /api and /static -> 127.0.0.1:8000
    ├── package.json
    └── src/
        ├── App.jsx         # Studio state, auth flow, session sync, theme toggle
        ├── index.css       # Light pastel & dark theme design tokens and layout
        └── components/
            ├── Header.jsx
            ├── Sidebar.jsx
            ├── Gallery.jsx
            ├── LightboxModal.jsx
            ├── AuthModal.jsx
            └── LoadingOverlay.jsx
```

---

## Setup & Local Development

### Prerequisites

- Python 3.10+
- Node.js 18+ and npm
- PostgreSQL (optional; falls back to local `vizzy_chat.db` SQLite if unavailable)

### 1. Backend Setup

```bash
git clone https://github.com/Kishore072004/Vizzy-Chat-AI-Image-Generation-Platform.git
cd Vizzy-Chat-AI-Image-Generation-Platform

python -m venv venv
# Windows:
venv\Scripts\activate
# macOS/Linux:
# source venv/bin/activate

pip install -r requirements.txt
pip install pillow opencv-python numpy
```

Create a `.env` file in the project root:

```env
HOST=0.0.0.0
PORT=8000
DATABASE_URL=postgresql://postgres:your_password@localhost:5432/vizzy_chat
SECRET_KEY=replace-with-a-long-random-secret

# Optional AI providers
STABILITY_API_KEY=
FREEPIK_API_KEY=
GEMINI_API_KEY=
OPENROUTER_API_KEY=
OPENROUTER_MODEL=google/gemini-2.0-flash-001
```

### 2. Frontend Build

```bash
cd frontend
npm install
npm run build
cd ..
```

### 3. Run the Server

```bash
uvicorn main:app --host 0.0.0.0 --port 8000
```

Open `http://127.0.0.1:8000` in your browser. FastAPI serves the built React app from `frontend/dist` and exposes `/static/generated/` for saved artwork.

For frontend hot-reload during development, run `npm run dev` inside `frontend/` alongside the FastAPI server (`vite.config.js` proxies `/api` and `/static` to `http://127.0.0.1:8000`).

---

## API Reference

| Method | Endpoint | Auth | Description |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/register` | Public | Register user and issue JWT token |
| `POST` | `/api/login` | Public | Authenticate user and issue JWT token |
| `GET` | `/api/me` | Bearer | Return current user profile |
| `GET` | `/api/chat/sessions` | Bearer | List user chat sessions |
| `GET` | `/api/chat/sessions/{session_id}` | Bearer | Load messages and artwork for a session |
| `POST` | `/api/generate/text-to-image` | Bearer | Generate image from prompt and style |
| `POST` | `/api/generate/image-to-image` | Bearer | Transform uploaded image by style & prompt |
| `POST` | `/api/llm/enhance-prompt` | Public | Expand prompt using Gemini / OpenRouter |
| `POST` | `/api/llm/chat` | Public | Chat with the creative assistant |
| `GET` | `/api/proxy-image` | Public | Direct image byte proxy endpoint |
| `GET` | `/api/health` | Public | Service, database, and LLM status check |
