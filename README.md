# 🚆 RAILSETU

**AI railway intelligence for Indian Railways.**
Live train tracking, PNR status, delay prediction, crowd sensing, and a multi-provider AI assistant.
*Connecting Journeys. Predicting Tomorrow.*

[![Next.js](https://img.shields.io/badge/Next.js-15-black?logo=next.js)](https://nextjs.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115-009688?logo=fastapi)](https://fastapi.tiangolo.com/)
[![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)](https://python.org/)
[![TypeScript](https://img.shields.io/badge/TypeScript-5.7-3178C6?logo=typescript&logoColor=white)](https://typescriptlang.org/)
[![License](https://img.shields.io/badge/License-MIT-green)](#license)

---

## 📖 Table of contents

- [What is RAILSETU](#what-is-railsetu)
- [Features](#features)
- [Tech stack](#tech-stack)
- [Architecture](#architecture)
- [Quick start](#quick-start)
- [Configuration](#configuration)
- [API overview](#api-overview)
- [Deployment](#deployment)
- [Testing](#testing)
- [Security](#security)
- [Docs](#docs)
- [License](#license)

---

## What is RAILSETU

RAILSETU is a full-stack web app for Indian Railways. It helps a traveller
track a train, check a PNR, predict delays, read crowd reports, plan a journey,
and ask questions in plain language. A multi-provider AI assistant answers
railway questions using live RAILSETU data and 15 tools. The app runs on
Next.js 15 and FastAPI, and it works even when no paid API key is set: it
shows stored timetable data and says clearly when live data is unavailable.

---

## Features

- **Live train tracking** — running status, position, delay, and route progress.
- **PNR status** — coach, berth, chart status, and boarding details.
- **Delay prediction** — model-based delay forecast with confidence.
- **Crowd sensing** — community crowd reports per train and station.
- **Digital twin** — network view with station and train markers.
- **Journey planner** — save journeys, notes, and alerts.
- **AI assistant** — chat with 15 tools, powered by Gemini, Cloudflare, or OpenRouter.
- **Account system** — email verification, password reset, JWT sessions.
- **Operations view** — control-room style dashboard for operators.
- **Knowledge layer** — optional dataset-based reference answers.
- **Honest data** — every value states its source and freshness. No invented live data.

---

## Tech stack

| Layer | Technology |
|---|---|
| Frontend | Next.js 15, React 19, TypeScript, Tailwind CSS, Framer Motion |
| Backend | FastAPI, Python 3.12, SQLAlchemy 2 (async), Pydantic v2 |
| Database | SQLite (dev) / PostgreSQL (prod) |
| AI | Gemini, Cloudflare Workers AI, OpenRouter (with fallback) |
| Live data | RailRadar (optional) |
| Auth | JWT access + refresh tokens, bcrypt, email verification |
| Charts | Recharts |

---

## Architecture

```
browser  ->  Next.js (port 3000)  ->  /api/* proxy  ->  FastAPI (port 8000)  ->  SQLite/Postgres
                                                          |
                                                          +-> RailRadar, AI providers (optional)
```

The browser calls `/api/*`. Next.js proxies it to the backend using
`BACKEND_URL`. The backend holds all secrets; no key reaches the browser.

---

## Quick start

### Prerequisites

- Python 3.12+
- Node.js 20+
- Git

### Backend

```bash
cd backend
python -m venv venv
# Windows
venv/Scripts/pip install -r requirements.txt
# macOS / Linux
# source venv/bin/activate && pip install -r requirements.txt
cp env.example .env
venv/Scripts/python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

### Frontend

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:3000. API docs: http://127.0.0.1:8000/docs.

---

## Configuration

All backend settings live in `backend/.env`. See `backend/env.example`.

| Variable | Purpose | Default |
|---|---|---|
| `APP_ENV` | `development` or `production` | `development` |
| `DATABASE_URL` | SQLite or Postgres URL | SQLite file |
| `JWT_SECRET_KEY` | Token signing secret | dev value (change in prod) |
| `SMTP_HOST` / `SMTP_FROM` | Verification email | empty (demo mode) |
| `RAILRADAR_API_KEY` | Live train data and PNR | empty |
| `GEMINI_API_KEY` | Primary AI provider | empty |
| `CLOUDFLARE_API_TOKEN` | Secondary AI provider | empty |
| `OPENROUTER_API_KEY` | Third AI provider | empty |
| `CORS_ORIGINS` | Allowed frontend origins | localhost |
| `SHOW_VERIFICATION_CODE` | Show code on page (demo) | `true` |

The app runs with no keys: it serves stored data and reports live data as
unavailable. It never invents data.

---

## API overview

Base URL: `http://127.0.0.1:8000/api/v1`

| Area | Endpoints |
|---|---|
| Health | `GET /health` |
| Auth | `POST /auth/register`, `/verify-email`, `/login`, `/refresh`, `/logout`, `/forgot-password`, `/reset-password`, `POST /auth/resend-verification` |
| Users | `GET /users/me`, `PATCH /users/me`, `GET /users/dashboard` |
| Railway | trains, stations, search, routes, tracking, map |
| PNR | `GET /pnr/{pnr}` |
| Prediction | delay prediction endpoints |
| Crowd | crowd report endpoints |
| Community | reports and feeds |
| Operations | control-room endpoints |
| Digital twin | network graph endpoints |
| Assistant | chat, status, config |
| Journeys | journeys, notifications, favourites |
| Knowledge | dataset reference endpoints |

Full interactive docs: `/docs` (Swagger) and `/redoc`.

---

## Deployment

### Backend on Render

- Root directory: `backend`
- Build command: `pip install -r requirements.txt`
- Start command: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
- Set env vars in the Render dashboard. Do not commit `.env`.
- Free tier blocks outbound SMTP (ports 25, 465, 587). Use demo mode or an HTTPS email API, or upgrade to a paid instance.

### Frontend on Vercel

- Root directory: `frontend`
- Set `BACKEND_URL=https://your-backend.onrender.com`
- Redeploy after changing it.

### Cross settings

- Set `CORS_ORIGINS` on the backend to the Vercel URL.
- Set `APP_ENV=production`, `DEBUG=false`, `SHOW_VERIFICATION_CODE=false` for production.
- Use a strong `JWT_SECRET_KEY` (32+ chars).

---

## Testing

Backend tests use pytest with a separate test database.

```bash
cd backend
venv/Scripts/python.exe -m pytest -q
```

Frontend tests use Vitest.

```bash
cd frontend
npm test
```

Tests never send real email or spend real API keys.

---

## Security

- `.env` is git-ignored; never commit secrets.
- Passwords are stored as one-way hashes.
- PNR responses are personal data; the backend does not store them.
- Rate limiting and security headers are on by default.
- Production start refuses unsafe config (weak JWT, debug on, code shown).

---

## Docs

More detail in `docs/`:

- `ARCHITECTURE.md` — system design
- `API_INTEGRATIONS.md` — provider adapters
- `AI_ASSISTANT.md` — assistant tools and providers
- `KNOWN_LIMITATIONS.md` — limits and caveats
- `API_KEYS_SETUP.md` — key setup guide

---

## License

MIT. See [LICENSE](LICENSE) if present.

---

**RAILSETU — Connecting Journeys. Predicting Tomorrow.**
