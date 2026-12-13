# 🚆 RAILSETU

### **Connecting Journeys. Predicting Tomorrow.**

[![Live Demo](https://img.shields.io/badge/🌐%20Live%20Demo-https%3A%2F%2Frailsetu-amber.vercel.app-000?logo=vercel&logoColor=white&style=for-the-badge)](https://railsetu-amber.vercel.app/)
[![API Status](https://img.shields.io/badge/⚡%20API-https%3A%2F%2Frailsetu--api.onrender.com-009688?logo=fastapi&logoColor=white&style=for-the-badge)](https://railsetu-api.onrender.com/docs)
[![Next.js](https://img.shields.io/badge/Next.js-15.1-000?logo=next.js&logoColor=white)](https://nextjs.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React 19](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![TypeScript](https://img.shields.io/badge/TypeScript-5.7-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Python 3.12](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Tailwind CSS](https://img.shields.io/badge/Tailwind-3.4-38B2AC?logo=tailwind-css&logoColor=white)](https://tailwindcss.com/)
[![License](https://img.shields.io/badge/License-MIT-green?style=flat)](#license)
[![Tests](https://img.shields.io/badge/Tests-249%20passing-brightgreen?style=flat)](docs/TESTING_REPORT.md)

---

> **RAILSETU** is a full-stack AI-powered railway intelligence platform for Indian Railways. Track live trains, check PNR status, predict delays, sense crowd levels, plan journeys, and chat with a multilingual AI assistant — all in one beautifully designed dashboard.

---

## 🎯 What It Does

RAILSETU transforms how travelers interact with Indian Railways by combining **live data**, **predictive analytics**, **community intelligence**, and **AI** into a single platform. Every piece of data carries a **source label** — you always know what's live, what's predicted, and what's community-reported.

### ✨ Core Features

| Feature | Description |
|---|---|
| 🚂 **Live Train Tracking** | Real-time running status, position, delay, and route progress with timeline visualization |
| 🎫 **PNR Status Enquiry** | Coach, berth, chart status, and boarding details with honest "unavailable" states |
| 📊 **Delay Prediction** | Model-based delay forecasts with confidence scores and transparent methodology |
| 👥 **Crowd Sensing** | Community-reported crowd levels per train and station with trust scoring |
| 🗺️ **Railway Map** | Unified map with stations, routes, and live train markers — all with data provenance |
| 🧠 **AI Assistant** | Multilingual chat (English, Hindi, Tamil, Kannada, Telugu) with 15 railway tools |
| 🎭 **Digital Twin** | 3D delay simulation engine that shows how disruptions propagate through the network |
| 📍 **Smart Journeys** | Save journeys, set tracking subscriptions, and receive notifications |
| 🏢 **Operations Centre** | Control-room style dashboard for operators with network analytics and alerts |
| 📚 **Knowledge Layer** | Dataset-grounded reference answers with multilingual glossary and safety rules |
| 🔐 **Full Auth System** | Email verification, password reset, JWT sessions with refresh token rotation |
| ❤️ **Favorites** | Save trains and stations for quick access from your passenger dashboard |

---

## 🌐 Live Deployment

| Component | URL | Status |
|---|---|---|
| **Frontend** | [railsetu-amber.vercel.app](https://railsetu-amber.vercel.app/) | 🟢 Live on Vercel |
| **Backend API** | [railsetu-api.onrender.com](https://railsetu-api.onrender.com) | 🟢 Live on Render |
| **API Docs** | [railsetu-api.onrender.com/docs](https://railsetu-api.onrender.com/docs) | 📖 Swagger UI |
| **ReDoc** | [railsetu-api.onrender.com/redoc](https://railsetu-api.onrender.com/redoc) | 📖 ReDoc |

---

## 🏗️ Architecture

```
┌─────────────────────────────────────────────────────────────────────┐
│                        BROWSER / MOBILE                              │
└───────────────────────────────┬─────────────────────────────────────┘
                                │  /api/* rewrite (next.config.js)
                                ▼
┌─────────────────────────────────────────────────────────────────────┐
│  FRONTEND — Next.js 15 (App Router)                                  │
│  • React 19 • TypeScript 5.7 • Tailwind 3.4 • Framer Motion         │
│  • 14 Routes: / /auth /passenger /journeys /tracking /pnr /map      │
│            /predict /crowd /community /twin /assistant /admin       │
│  • Auth Context (JWT + refresh) • Page-level fetch • HUD design     │
└───────────────────────────────┬─────────────────────────────────────┘
                                │  HTTPS
                                ▼
┌─────────────────────────────────────────────────────────────────────┐
│  BACKEND — FastAPI 0.115 (Python 3.12)                               │
│  • SQLAlchemy 2 async • Pydantic v2 • Alembic migrations            │
│  • CORS • Security Headers • Per-IP Rate Limiting                   │
│  • JWT Auth (access + refresh tokens) • bcrypt password hashing     │
│  • Multi-provider AI (Gemini → Cloudflare → OpenRouter → OpenAI)    │
└───────────────────────────────┬─────────────────────────────────────┘
                                │  Async ORM
                                ▼
┌─────────────────────────────────────────────────────────────────────┐
│  DATABASE — SQLite (dev) / PostgreSQL (prod)                         │
│  • 22 Tables • UTC timestamps • Data provenance tracking            │
│  • Idempotent indexes • Seed data (25 stations, 8 trains)           │
└─────────────────────────────────────────────────────────────────────┘
                                │
        ┌───────────────────────┼───────────────────────┐
        ▼                       ▼                       ▼
   🚂 RailRadar            🤖 AI Providers         📧 SMTP
   (Live Data)            (Gemini/CF/OpenRouter)   (Email)
```

### Key Design Principles

1. **Honest Data** — Every value shows its source. Missing data = "unavailable" state, never invented data.
2. **Multi-Provider AI** — Requests route through Gemini → Cloudflare → OpenRouter → OpenAI with circuit breakers and parallel hedging.
3. **Safety First** — Production startup refuses weak JWT secrets, debug mode, or exposed verification codes.
4. **Async Everything** — SQLAlchemy async ORM, async AI clients, async email delivery.
5. **Role-Based Access** — Passenger and admin roles with granular endpoint protection.

---

## 🛠️ Tech Stack

### Frontend
| Technology | Version | Purpose |
|---|---|---|
| **Next.js** | 15.1 | App Router, SSR, API proxy |
| **React** | 19.0 | UI components |
| **TypeScript** | 5.7 | Type safety |
| **Tailwind CSS** | 3.4 | Utility-first styling |
| **Framer Motion** | 11.15 | Animations |
| **Recharts** | 2.15 | Data visualization |
| **Lucide React** | 0.468 | Icon library |

### Backend
| Technology | Version | Purpose |
|---|---|---|
| **FastAPI** | 0.115 | API framework |
| **Python** | 3.12 | Runtime |
| **SQLAlchemy** | 2.0 (async) | ORM |
| **Pydantic** | 2.10 | Validation |
| **Alembic** | 1.14 | Migrations |
| **python-jose** | 3.3 | JWT tokens |
| **passlib** | 1.7 | bcrypt hashing |
| **httpx** | 0.28 | Async HTTP client |
| **openai** | 1.58 | AI provider SDK |

### Infrastructure
| Service | Provider | Purpose |
|---|---|---|
| **Frontend Hosting** | Vercel | CDN, SSR, edge functions |
| **Backend Hosting** | Render | API server, PostgreSQL |
| **Database** | SQLite / PostgreSQL | Data persistence |
| **AI Providers** | Gemini, Cloudflare, OpenRouter | LLM inference |
| **Live Data** | RailRadar API | Train tracking, PNR |

---

## 🚀 Quick Start

### Prerequisites
- **Python 3.12+**
- **Node.js 20+**
- **Git**

### 1. Clone the Repository
```bash
git clone https://github.com/<your-username>/railsetu.git
cd railsetu
```

### 2. Backend Setup
```bash
cd backend

# Create virtual environment
python -m venv venv

# Activate (Linux/macOS)
source venv/bin/activate

# Activate (Windows)
venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Configure environment
cp env.example .env
# Edit .env with your settings (JWT secret, API keys, etc.)

# Initialize database and start server
python -c "from app.models import init_db; import asyncio; asyncio.run(init_db())"
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Backend runs at `http://127.0.0.1:8000` — API docs at `/docs`

### 3. Frontend Setup
```bash
cd frontend

# Install dependencies
npm install

# Configure backend URL
# Set BACKEND_URL=http://127.0.0.1:8000 in .env.local

# Start dev server
npm run dev
```

Frontend runs at `http://localhost:3000`

---

## ⚙️ Configuration

All backend settings live in `backend/.env`. See `backend/env.example` for the full list.

| Variable | Purpose | Default |
|---|---|---|
| `APP_ENV` | `development` or `production` | `development` |
| `DATABASE_URL` | SQLite or PostgreSQL URL | `sqlite+aiosqlite:///./railsetu.db` |
| `JWT_SECRET_KEY` | Token signing secret (**change in prod!**) | dev value |
| `RAILRADAR_API_KEY` | Live train data and PNR | empty |
| `GEMINI_API_KEY` | Primary AI provider | empty |
| `CLOUDFLARE_API_TOKEN` | Secondary AI provider | empty |
| `OPENROUTER_API_KEY` | Tertiary AI provider | empty |
| `SMTP_HOST` / `SMTP_FROM` | Verification email | empty (demo mode) |
| `CORS_ORIGINS` | Allowed frontend origins | localhost |
| `SHOW_VERIFICATION_CODE` | Show code on page (demo) | `true` |

> 💡 **The app runs with NO API keys.** It serves stored timetable data and clearly states when live data is unavailable. It never invents data.

---

## 📡 API Overview

Base URL: `http://127.0.0.1:8000/api/v1`

| Area | Key Endpoints |
|---|---|
| **Health** | `GET /health` |
| **Auth** | `POST /auth/register`, `/verify-email`, `/login`, `/refresh`, `/logout`, `/forgot-password`, `/reset-password` |
| **Users** | `GET /users/me`, `PATCH /users/me`, `GET /users/dashboard` |
| **Railway** | Trains, stations, search, routes, trains-between |
| **Tracking** | `GET /tracking/{number}` — live status, timeline, snapshots |
| **PNR** | `GET /pnr/{pnr}` — coach, berth, chart status |
| **Prediction** | ETA, delay, and punctuality predictions |
| **Crowd** | Crowd reports, hotspots, alerts |
| **Community** | Reports, voting, trust scoring, moderation |
| **Operations** | Network analytics, delays, stations, alerts |
| **Digital Twin** | Delay simulation, propagation model, history |
| **Assistant** | Chat (streaming SSE), conversations, tools, providers |
| **Journeys** | Save, track, notify, preferences, favorites |
| **Knowledge** | Dataset reference, glossary, safety rules |

Interactive documentation: **`/docs`** (Swagger) and **`/redoc`** (ReDoc)

---

## 🧪 Testing

The project has a comprehensive test suite with **249 passing tests**.

### Backend
```bash
cd backend
./venv/Scripts/python.exe -m pytest tests -q
```

Tests cover:
- ✅ Authentication (register, verify, login, refresh, reset)
- ✅ Railway domain (trains, stations, routes, search)
- ✅ Tracking, prediction, crowd, community
- ✅ Digital twin simulation
- ✅ AI assistant routing and fallback
- ✅ Knowledge layer retrieval
- ✅ Startup safety guards and index creation
- ✅ Integration smoke tests (72 HTTP calls)

### Frontend
```bash
cd frontend
npx tsc --noEmit    # Type check
npm run build       # Production build
npm test            # Vitest
```

---

## 🔒 Security

- **`.env` is git-ignored** — never commit secrets
- **Passwords** stored as bcrypt one-way hashes
- **JWT tokens** with access (15 min) + refresh (7 days) rotation
- **Refresh token revocation** on logout and password reset
- **Rate limiting** per-IP to prevent abuse
- **Security headers** (CSP, X-Frame-Options, etc.)
- **Production guards** — refuses weak JWT, debug mode, exposed codes
- **PNR data** never stored — personal data handled in-memory
- **Role-based access** — passenger vs admin endpoints
- **CORS** configured for specific origins only

---

## 📚 Documentation

Detailed documentation in `docs/`:

| Document | Description |
|---|---|
| [ARCHITECTURE.md](docs/ARCHITECTURE.md) | System design, data flow, module responsibilities |
| [AI_ASSISTANT.md](docs/AI_ASSISTANT.md) | AI tools, providers, multilingual support |
| [API_INTEGRATIONS.md](docs/API_INTEGRATIONS.md) | RailRadar, AI provider adapters |
| [KNOWLEDGE_LAYER.md](docs/KNOWLEDGE_LAYER.md) | Dataset-grounded reference answers |
| [IMPLEMENTATION_PROGRESS.md](docs/IMPLEMENTATION_PROGRESS.md) | 24-phase development history |
| [TESTING_REPORT.md](docs/TESTING_REPORT.md) | Test results, browser verification |
| [EXTERNAL_DEPENDENCIES.md](docs/EXTERNAL_DEPENDENCIES.md) | Third-party services |
| [TECHNOLOGY_DECISIONS.md](docs/TECHNOLOGY_DECISIONS.md) | Stack selection rationale |
| [KNOWN_LIMITATIONS.md](docs/KNOWN_LIMITATIONS.md) | Current limits and caveats |

---

## 🗺️ Feature Roadmap

### ✅ Completed (24 Phases)
- [x] Application foundation (FastAPI + Next.js)
- [x] Database & railway domain (22 tables, seed data)
- [x] Authentication & passenger experience
- [x] Train discovery & data integration
- [x] Real-time train tracking
- [x] Unified railway intelligence map
- [x] Predictive ETA & delay intelligence
- [x] CrowdSense community reporting
- [x] Operations intelligence centre
- [x] Railway digital twin (3D simulation)
- [x] AI assistant with 15 tools
- [x] Smart journeys & notifications
- [x] Full system integration & hardening
- [x] Dataset knowledge layer (multilingual)
- [x] Independent validation & stabilization

### 🚧 In Progress
- [ ] Alembic migration files
- [ ] httpOnly cookies + CSP hardening
- [ ] Redis for cache & WebSocket fan-out
- [ ] Seat availability & fare enquiry
- [ ] SMS notifications

---

## 🤝 Contributing

Contributions are welcome! Here's how to get started:

1. **Fork** the repository
2. **Create** a feature branch: `git checkout -b feature/amazing-feature`
3. **Commit** your changes: `git commit -m 'Add amazing feature'`
4. **Push** to the branch: `git push origin feature/amazing-feature`
5. **Open** a Pull Request

### Development Guidelines
- Follow the existing code style (TypeScript strict, Python PEP 8)
- Add tests for new features
- Update documentation
- Keep commits atomic and descriptive

---

## 📄 License

This project is licensed under the **MIT License** — see the [LICENSE](LICENSE) file for details.

```
MIT License

Copyright (c) 2026 RAILSETU

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

---

## 🙏 Acknowledgments

- **Indian Railways** — for the rich railway network that inspired this project
- **RailRadar** — for the live train data API
- **Google Gemini, Cloudflare, OpenRouter** — for AI inference
- **Next.js, FastAPI, SQLAlchemy** — for the incredible open-source frameworks
- **The open-source community** — for the tools that made this possible

---

## 📬 Contact

- **Live Demo:** [railsetu-amber.vercel.app](https://railsetu-amber.vercel.app/)
- **API Docs:** [railsetu-api.onrender.com/docs](https://railsetu-api.onrender.com/docs)
- **Issues:** [GitHub Issues](https://github.com/<your-username>/railsetu/issues)
- **Discussions:** [GitHub Discussions](https://github.com/<your-username>/railsetu/discussions)

---

<div align="center">

### 🚆 RAILSETU — Connecting Journeys. Predicting Tomorrow.

[⬆ Back to Top](#railsetu)
[🌐 Live Demo](https://railsetu-amber.vercel.app/)
[📖 API Docs](https://railsetu-api.onrender.com/docs)
[📚 Documentation](docs/)

</div>
