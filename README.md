
<!-- ========================================================= -->
<!--                       RAILSETU                            -->
<!-- ========================================================= -->

<div align="center">

<a href="https://github.com/VetrivelRavichandiran/RAILSETU">
  <img src="https://capsule-render.vercel.app/api?type=venom&height=260&color=0:080B1A,35:101D3D,70:173B66,100:542A83&text=RAILSETU&fontColor=FFFFFF&fontSize=82&fontAlignY=43&desc=CONNECTING%20JOURNEYS.%20PREDICTING%20TOMORROW.&descSize=17&descAlignY=63&animation=fadeIn&stroke=00E5FF&strokeWidth=1" width="100%" alt="RAILSETU banner"/>
</a>

<br/>

### Intelligent Railway Infrastructure. One Connected Experience.

<p>
  <a href="https://railsetu-amber.vercel.app/">
    <img src="https://img.shields.io/badge/EXPLORE%20LIVE%20DEMO-00D9FF?style=for-the-badge&logo=vercel&logoColor=07111F" alt="Live Demo"/>
  </a>
  <a href="https://railsetu-api.onrender.com/docs">
    <img src="https://img.shields.io/badge/API%20DOCUMENTATION-8B5CF6?style=for-the-badge&logo=fastapi&logoColor=white" alt="API Docs"/>
  </a>
  <a href="https://github.com/VetrivelRavichandiran/RAILSETU">
    <img src="https://img.shields.io/badge/SOURCE%20CODE-171923?style=for-the-badge&logo=github&logoColor=white" alt="GitHub"/>
  </a>
</p>

<p>
  <img src="https://img.shields.io/badge/NEXT.JS-15.1-FFFFFF?style=flat-square&logo=next.js&logoColor=black"/>
  <img src="https://img.shields.io/badge/REACT-19-61DAFB?style=flat-square&logo=react&logoColor=black"/>
  <img src="https://img.shields.io/badge/TYPESCRIPT-5.7-3178C6?style=flat-square&logo=typescript&logoColor=white"/>
  <img src="https://img.shields.io/badge/FASTAPI-0.115-009688?style=flat-square&logo=fastapi&logoColor=white"/>
  <img src="https://img.shields.io/badge/PYTHON-3.12-3776AB?style=flat-square&logo=python&logoColor=white"/>
  <img src="https://img.shields.io/badge/TAILWIND-3.4-06B6D4?style=flat-square&logo=tailwindcss&logoColor=white"/>
</p>

<p>
  <img src="https://img.shields.io/badge/AI%20POWERED-YES-8B5CF6?style=flat-square"/>
  <img src="https://img.shields.io/badge/AI%20RAILWAY%20TOOLS-15-00C9A7?style=flat-square"/>
  <img src="https://img.shields.io/badge/LANGUAGES-5-00D9FF?style=flat-square"/>
  <img src="https://img.shields.io/badge/TESTS-249%20PASSING-22C55E?style=flat-square"/>
  <img src="https://img.shields.io/badge/LICENSE-MIT-F59E0B?style=flat-square"/>
</p>

<br/>

**RAILSETU** is a full-stack, AI-powered railway intelligence platform designed to transform the way people interact with Indian Railways.

Track trains, check PNR status, predict delays, understand crowd conditions, explore railway networks, simulate disruptions, and interact with a multilingual AI assistant — all through one unified platform.

<br/>

<a href="https://railsetu-amber.vercel.app/">
  <img src="https://img.shields.io/badge/OPEN%20RAILSETU%20LIVE-Experience%20the%20Platform-00D9FF?style=for-the-badge&labelColor=10172A" alt="Open RAILSETU"/>
</a>

</div>

---

## 🔷 THE VISION

Railway information is often distributed across multiple services, interfaces, and information channels.

RAILSETU brings these experiences together into a unified railway intelligence ecosystem.

Rather than simply displaying railway information, the platform combines:

- **Live Intelligence** — Access train-running information and railway data.
- **Predictive Intelligence** — Estimate delays and understand potential disruptions.
- **Community Intelligence** — Collect crowd reports and community observations.
- **Artificial Intelligence** — Provide conversational railway assistance through specialized tools.
- **Network Intelligence** — Visualize railway infrastructure and simulate disruption propagation.

### The Core Philosophy

> Every piece of information should communicate what it represents, where it comes from, and whether it is live, predicted, or community-reported.

RAILSETU prioritizes transparent data provenance. When information is unavailable, the platform communicates that clearly instead of inventing a result.

---

## 🟦 PLATFORM CAPABILITIES

<table>
<tr>
<td width="50%" valign="top">

### 🚆 Live Train Intelligence

- Running status and train position
- Route progress and delay information
- Timeline-based train visualization
- Live-data availability indicators

</td>
<td width="50%" valign="top">

### 🎫 PNR Intelligence

- PNR status enquiry
- Coach and berth information
- Chart status and boarding details
- Explicit unavailable states

</td>
</tr>
<tr>
<td width="50%" valign="top">

### 📊 Predictive Delay Intelligence

- Model-based delay forecasts
- Confidence scores
- ETA and punctuality predictions
- Transparent prediction methodology

</td>
<td width="50%" valign="top">

### 👥 CrowdSense

- Community crowd reports
- Train and station crowd information
- Trust scoring
- Crowd hotspots and alerts

</td>
</tr>
<tr>
<td width="50%" valign="top">

### 🗺️ Railway Intelligence Map

- Railway stations and routes
- Live train markers
- Unified railway visualization
- Data provenance indicators

</td>
<td width="50%" valign="top">

### 🧠 Multilingual AI Assistant

- English
- Hindi
- Tamil
- Kannada
- Telugu
- 15 specialized railway tools

</td>
</tr>
<tr>
<td width="50%" valign="top">

### 🎭 Railway Digital Twin

- 3D railway delay simulation
- Disruption propagation modelling
- Network-level visualization
- Simulation history

</td>
<td width="50%" valign="top">

### 📍 Smart Journey Management

- Save journeys
- Tracking subscriptions
- Notifications
- User preferences and favorites

</td>
</tr>
<tr>
<td width="50%" valign="top">

### 🏢 Operations Intelligence Centre

- Network analytics
- Delay monitoring
- Station-level information
- Operational alerts

</td>
<td width="50%" valign="top">

### 🔐 Secure Passenger Experience

- Email verification
- Password reset
- JWT authentication
- Refresh token rotation
- Role-based access control

</td>
</tr>
</table>

---

## 🟪 SYSTEM ARCHITECTURE

RAILSETU follows a layered full-stack architecture connecting the passenger interface, backend intelligence services, database, and external integrations.

```mermaid
flowchart TB
    USER(["👤 Passenger / Operator"])

    subgraph FRONTEND["PRESENTATION LAYER"]
        WEB["Next.js 15"]
        REACT["React 19 + TypeScript"]
        UI["Tailwind CSS + Framer Motion"]
        MAP["Railway Dashboard & Maps"]
    end

    subgraph BACKEND["APPLICATION & INTELLIGENCE LAYER"]
        API["FastAPI REST API"]
        AUTH["Authentication & Authorization"]
        RAIL["Railway Domain Services"]
        PRED["Prediction Engine"]
        CROWD["CrowdSense Services"]
        TWIN["Digital Twin Engine"]
        AI["AI Assistant Orchestrator"]
        KNOW["Knowledge Layer"]
    end

    subgraph DATA["DATA LAYER"]
        ORM["SQLAlchemy Async ORM"]
        DB[("SQLite / PostgreSQL")]
    end

    subgraph EXTERNAL["EXTERNAL INTEGRATIONS"]
        RR["RailRadar API"]
        LLM["Gemini / Cloudflare / OpenRouter"]
        SMTP["SMTP Email Service"]
    end

    USER --> WEB
    WEB --> REACT
    REACT --> UI
    REACT --> MAP
    WEB --> API

    API --> AUTH
    API --> RAIL
    API --> PRED
    API --> CROWD
    API --> TWIN
    API --> AI
    API --> KNOW

    AUTH --> ORM
    RAIL --> ORM
    PRED --> ORM
    CROWD --> ORM
    TWIN --> ORM
    KNOW --> ORM
    ORM --> DB

    RAIL --> RR
    AI --> LLM
    AUTH --> SMTP

    classDef frontend fill:#102A43,stroke:#00D9FF,color:#FFFFFF,stroke-width:2px
    classDef backend fill:#25164B,stroke:#A78BFA,color:#FFFFFF,stroke-width:2px
    classDef data fill:#123B36,stroke:#34D399,color:#FFFFFF,stroke-width:2px
    classDef external fill:#402B16,stroke:#FBBF24,color:#FFFFFF,stroke-width:2px
    classDef user fill:#123A55,stroke:#38BDF8,color:#FFFFFF,stroke-width:2px

    class WEB,REACT,UI,MAP frontend
    class API,AUTH,RAIL,PRED,CROWD,TWIN,AI,KNOW backend
    class ORM,DB data
    class RR,LLM,SMTP external
    class USER user
```

### Technology Stack

<table>
<tr>
<th align="left">Layer</th>
<th align="left">Technology</th>
<th align="left">Purpose</th>
</tr>
<tr>
<td rowspan="7"><b>Frontend</b></td>
<td>Next.js 15.1</td>
<td>Application framework, App Router, SSR and API proxy</td>
</tr>
<tr><td>React 19</td><td>Component-based user interface</td></tr>
<tr><td>TypeScript 5.7</td><td>Type-safe application development</td></tr>
<tr><td>Tailwind CSS 3.4</td><td>Utility-first styling</td></tr>
<tr><td>Framer Motion 11.15</td><td>Interface animations</td></tr>
<tr><td>Recharts 2.15</td><td>Data visualization</td></tr>
<tr><td>Lucide React 0.468</td><td>Icon system</td></tr>
<tr>
<td rowspan="9"><b>Backend</b></td>
<td>FastAPI 0.115</td>
<td>Asynchronous REST API framework</td>
</tr>
<tr><td>Python 3.12</td><td>Backend runtime</td></tr>
<tr><td>SQLAlchemy 2.0</td><td>Asynchronous ORM</td></tr>
<tr><td>Pydantic 2.10</td><td>Data validation</td></tr>
<tr><td>Alembic 1.14</td><td>Database migrations</td></tr>
<tr><td>python-jose 3.3</td><td>JWT token handling</td></tr>
<tr><td>Passlib 1.7</td><td>Password hashing</td></tr>
<tr><td>HTTPX 0.28</td><td>Asynchronous HTTP requests</td></tr>
<tr><td>OpenAI SDK 1.58</td><td>AI provider integration</td></tr>
<tr>
<td><b>Infrastructure</b></td>
<td>Vercel + Render</td>
<td>Frontend and backend hosting</td>
</tr>
<tr>
<td><b>Database</b></td>
<td>SQLite / PostgreSQL</td>
<td>Development and production persistence</td>
</tr>
<tr>
<td><b>AI Integration</b></td>
<td>Gemini / Cloudflare / OpenRouter</td>
<td>Multi-provider LLM inference</td>
</tr>
<tr>
<td><b>Railway Data</b></td>
<td>RailRadar API</td>
<td>Train-running data and PNR integration</td>
</tr>
</table>

---

## 🧠 AI ASSISTANT ARCHITECTURE

The RAILSETU AI Assistant is designed around a multi-provider architecture and specialized railway tools.

It supports multilingual conversations and routes requests through configured AI providers.

```mermaid
flowchart TD
    A(["Passenger Query"]) --> B["Language & Intent Understanding"]
    B --> C["AI Assistant Orchestrator"]
    C --> D{"Select Railway Tool"}

    D --> T1["Train Information"]
    D --> T2["PNR Enquiry"]
    D --> T3["Delay Intelligence"]
    D --> T4["Station Information"]
    D --> T5["Journey Assistance"]
    D --> T6["Other Specialized Tools"]

    T1 --> E["Railway Services & Data"]
    T2 --> E
    T3 --> E
    T4 --> E
    T5 --> E
    T6 --> E

    E --> F["Contextual Response Generation"]
    F --> G["Multilingual Answer"]
    G --> H(["Passenger"])

    C --> P["Multi-Provider AI Routing"]
    P --> P1["Gemini"]
    P --> P2["Cloudflare"]
    P --> P3["OpenRouter"]
    P --> P4["OpenAI"]

    classDef main fill:#152B4A,stroke:#00D9FF,color:#FFFFFF,stroke-width:2px
    classDef tools fill:#2B1D4D,stroke:#A78BFA,color:#FFFFFF
    classDef providers fill:#143A35,stroke:#34D399,color:#FFFFFF
    class A,B,C,E,F,G,H main
    class D,T1,T2,T3,T4,T5,T6 tools
    class P,P1,P2,P3,P4 providers
```

### Multi-Provider AI Strategy

The configured provider sequence is:

1. Google Gemini
2. Cloudflare
3. OpenRouter
4. OpenAI

The architecture includes provider fallback, circuit breakers, and parallel hedging mechanisms.

### AI Capabilities

- Multilingual railway assistance.
- Specialized railway tools.
- Contextual railway information.
- Provider fallback architecture.
- Dataset-grounded reference answers.
- Multilingual glossary and railway safety knowledge.

---

## 🎭 RAILWAY DIGITAL TWIN

The Digital Twin introduces a simulation-oriented approach to understanding railway disruptions.

Instead of only presenting delay information, it provides a way to visualize how disruptions can propagate through a railway network.

```mermaid
flowchart TD
    A(["Railway Network Data"]) --> B["Digital Twin Engine"]
    B --> C["Network State Representation"]
    C --> D["Disruption Input"]
    D --> E["Delay Propagation Model"]
    E --> F["Simulation Processing"]
    F --> G["Network Impact Visualization"]
    G --> H["Simulation History"]

    classDef input fill:#123B55,stroke:#38BDF8,color:#FFFFFF
    classDef engine fill:#2A1B50,stroke:#A78BFA,color:#FFFFFF
    classDef output fill:#123B36,stroke:#34D399,color:#FFFFFF

    class A,D input
    class B,C,E,F engine
    class G,H output
```

### Digital Twin Highlights

- Railway delay simulation.
- Disruption propagation modelling.
- Network-level impact visualization.
- Simulation history.

---

## 📡 DATA FLOW & TRANSPARENCY

A major design principle of RAILSETU is to distinguish between live, predicted, stored, and community-generated information.

```mermaid
flowchart LR
    A["External Railway Data"] --> E["Data Processing"]
    B["Prediction Services"] --> E
    C["Community Reports"] --> E
    D["Stored Railway Data"] --> E

    E --> F["Data Validation"]
    F --> G["Source Classification"]
    G --> H["API Response"]
    H --> I["RAILSETU Dashboard"]

    classDef source fill:#17334F,stroke:#38BDF8,color:#FFFFFF
    classDef process fill:#2A1D4D,stroke:#A78BFA,color:#FFFFFF
    classDef output fill:#123D36,stroke:#34D399,color:#FFFFFF

    class A,B,C,D source
    class E,F,G,H process
    class I output
```

**Data integrity principles:**

- Every value should retain its source context.
- Unavailable information should remain explicitly unavailable.
- Predictions should be distinguishable from live observations.
- Community reports should not be presented as verified live railway data.

---

## 🌐 LIVE DEPLOYMENT

<div align="center">

| Service | Deployment | Status / Access |
|:---|:---|:---|
| **Frontend** | [RAILSETU Web Application](https://railsetu-amber.vercel.app/) | Vercel |
| **Backend** | [RAILSETU API](https://railsetu-api.onrender.com) | Render |
| **Swagger UI** | [Interactive API Documentation](https://railsetu-api.onrender.com/docs) | Available |
| **ReDoc** | [API Reference](https://railsetu-api.onrender.com/redoc) | Available |

</div>

> Deployment links are provided for direct access. Live availability may vary depending on hosting and service conditions.

---

## 🚀 GETTING STARTED

Want to explore or run RAILSETU locally?

Follow these steps.

### Prerequisites

Make sure the following are installed:

- Python 3.12+
- Node.js 20+
- npm
- Git

### 1. Clone the Repository

```bash
git clone https://github.com/VetrivelRavichandiran/RAILSETU.git

cd RAILSETU
```

### 2. Configure the Backend

```bash
cd backend

python -m venv venv
```

Activate the virtual environment.

**Windows:**

```powershell
venv\Scripts\activate
```

**Linux / macOS:**

```bash
source venv/bin/activate
```

Install the dependencies:

```bash
pip install -r requirements.txt
```

Configure environment variables:

```bash
copy env.example .env
```

For Linux / macOS:

```bash
cp env.example .env
```

Edit `.env` with the required configuration.

Initialize the database:

```bash
python -c "from app.models import init_db; import asyncio; asyncio.run(init_db())"
```

Start the backend:

```bash
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Backend:

```text
http://127.0.0.1:8000
```

API documentation:

```text
http://127.0.0.1:8000/docs
```

### 3. Configure the Frontend

Open a new terminal:

```bash
cd frontend
```

Install dependencies:

```bash
npm install
```

Configure the backend URL in `.env.local`:

```env
BACKEND_URL=http://127.0.0.1:8000
```

Start the development server:

```bash
npm run dev
```

Frontend:

```text
http://localhost:3000
```

---

## ⚙️ ENVIRONMENT CONFIGURATION

Backend configuration is managed through `backend/.env`.

Refer to `backend/env.example` for the complete configuration list.

| Variable | Purpose |
|:---|:---|
| `APP_ENV` | Development or production environment |
| `DATABASE_URL` | SQLite or PostgreSQL connection |
| `JWT_SECRET_KEY` | JWT signing secret |
| `RAILRADAR_API_KEY` | Railway data integration |
| `GEMINI_API_KEY` | Primary AI provider |
| `CLOUDFLARE_API_TOKEN` | Secondary AI provider |
| `OPENROUTER_API_KEY` | Tertiary AI provider |
| `SMTP_HOST` | Email service host |
| `SMTP_FROM` | Email sender |
| `CORS_ORIGINS` | Allowed frontend origins |
| `SHOW_VERIFICATION_CODE` | Development verification-code display |

### Running Without API Keys

RAILSETU can run without external API keys using available stored railway data.

When live information is unavailable, the application communicates that limitation rather than generating fabricated railway information.

**Important:** Configure real API credentials and production-safe secrets before deploying your own instance.

---

## 🔌 API OVERVIEW

Base URL:

```text
http://127.0.0.1:8000/api/v1
```

| Domain | Capabilities |
|:---|:---|
| Health | Service health checks |
| Authentication | Registration, verification, login, refresh, logout and password reset |
| Users | Profile, dashboard and preferences |
| Railway | Train and station search, routes and trains between stations |
| Tracking | Running status, timeline and snapshots |
| PNR | PNR enquiry and status |
| Prediction | ETA, delay and punctuality predictions |
| Crowd | Crowd reports, hotspots and alerts |
| Community | Reports, voting, trust scoring and moderation |
| Operations | Network analytics, delays, stations and alerts |
| Digital Twin | Delay simulation and propagation |
| Assistant | Chat, streaming SSE, conversations and tools |
| Journeys | Journey management, tracking and notifications |
| Knowledge | Dataset references, glossary and safety rules |

### Interactive API Documentation

- [Swagger UI](https://railsetu-api.onrender.com/docs)
- [ReDoc](https://railsetu-api.onrender.com/redoc)

---

## 🧪 TESTING & VALIDATION

<div align="center">

<img src="https://img.shields.io/badge/TEST%20SUITE-249%20PASSING-16A34A?style=for-the-badge&logo=checkmarx&logoColor=white"/>

<br/>

**249 passing tests — as reported by the project test suite.**

</div>

### Backend Testing

Run the backend tests:

```bash
cd backend

./venv/Scripts/python.exe -m pytest tests -q
```

The test suite covers:

- Authentication and account workflows.
- Railway domain services.
- Train, station and route operations.
- Tracking, prediction and crowd services.
- Community reporting.
- Digital Twin simulation.
- AI assistant routing and fallback.
- Knowledge layer retrieval.
- Startup safety guards and index creation.
- Integration smoke tests, including 72 HTTP calls.

### Frontend Validation

TypeScript validation:

```bash
npx tsc --noEmit
```

Production build:

```bash
npm run build
```

Frontend tests:

```bash
npm test
```

---

## 🔐 SECURITY ARCHITECTURE

Security is integrated into the backend and application workflows.

| Security Layer | Implementation |
|:---|:---|
| Password Protection | bcrypt one-way hashing |
| Authentication | JWT access and refresh tokens |
| Access Token | 15-minute lifetime |
| Refresh Token | 7-day lifetime |
| Token Management | Refresh token rotation and revocation |
| Rate Limiting | Per-IP request limiting |
| Security Headers | CSP, X-Frame-Options and related headers |
| Authorization | Passenger and administrator roles |
| CORS | Configured allowed origins |
| Production Guards | Rejects weak JWT secrets, debug mode and exposed verification codes |
| PNR Privacy | PNR data is not stored; handled in memory |

**Security practices:**

- Environment secrets are excluded from version control.
- Production configurations must use strong secrets.
- Refresh tokens are revoked on logout and password reset.
- Administrative endpoints use role-based protection.

---

## 🗄️ DATABASE DESIGN

RAILSETU uses SQLAlchemy's asynchronous ORM with SQLite for development and PostgreSQL for production.

### Database Characteristics

- 22 database tables.
- UTC timestamps.
- Data provenance tracking.
- Idempotent indexes.
- Seed data containing 25 stations and 8 trains.

```mermaid
flowchart TB
    API["FastAPI Services"] --> ORM["SQLAlchemy Async ORM"]
    ORM --> AUTH["Authentication Data"]
    ORM --> RAIL["Railway Domain Data"]
    ORM --> USER["Passenger & Journey Data"]
    ORM --> CROWD["Community & Crowd Data"]
    ORM --> KNOW["Knowledge Data"]
    AUTH --> DB[("Database")]
    RAIL --> DB
    USER --> DB
    CROWD --> DB
    KNOW --> DB

    classDef service fill:#142D4B,stroke:#38BDF8,color:#FFFFFF
    classDef domain fill:#281C4A,stroke:#A78BFA,color:#FFFFFF
    classDef database fill:#123C35,stroke:#34D399,color:#FFFFFF

    class API,ORM service
    class AUTH,RAIL,USER,CROWD,KNOW domain
    class DB database
```

---

## 📚 PROJECT DOCUMENTATION

Detailed technical documentation is maintained in the `docs/` directory.

| Document | Description |
|:---|:---|
| [ARCHITECTURE.md](docs/ARCHITECTURE.md) | System architecture and module responsibilities |
| [AI_ASSISTANT.md](docs/AI_ASSISTANT.md) | AI tools, providers and multilingual support |
| [API_INTEGRATIONS.md](docs/API_INTEGRATIONS.md) | RailRadar and AI provider integrations |
| [KNOWLEDGE_LAYER.md](docs/KNOWLEDGE_LAYER.md) | Dataset-grounded reference answers |
| [IMPLEMENTATION_PROGRESS.md](docs/IMPLEMENTATION_PROGRESS.md) | 24-phase development history |
| [TESTING_REPORT.md](docs/TESTING_REPORT.md) | Test results and browser verification |
| [EXTERNAL_DEPENDENCIES.md](docs/EXTERNAL_DEPENDENCIES.md) | Third-party services |
| [TECHNOLOGY_DECISIONS.md](docs/TECHNOLOGY_DECISIONS.md) | Technology selection rationale |
| [KNOWN_LIMITATIONS.md](docs/KNOWN_LIMITATIONS.md) | Current limitations and caveats |

---

## 🛣️ DEVELOPMENT ROADMAP

### <img src="https://img.shields.io/badge/COMPLETED-22C55E?style=flat-square"/> Implemented Development Phases

- [x] Application foundation — FastAPI and Next.js.
- [x] Database and railway domain.
- [x] Authentication and passenger experience.
- [x] Train discovery and data integration.
- [x] Real-time train tracking.
- [x] Unified railway intelligence map.
- [x] Predictive ETA and delay intelligence.
- [x] CrowdSense community reporting.
- [x] Operations intelligence centre.
- [x] Railway Digital Twin.
- [x] AI assistant with 15 tools.
- [x] Smart journeys and notifications.
- [x] Full-system integration and hardening.
- [x] Dataset knowledge layer with multilingual support.
- [x] Independent validation and stabilization.

### <img src="https://img.shields.io/badge/PLANNED-8B5CF6?style=flat-square"/> Future Improvements

- [ ] Alembic migration files.
- [ ] httpOnly cookies and CSP hardening.
- [ ] Redis caching and WebSocket fan-out.
- [ ] Seat availability and fare enquiry.
- [ ] SMS notifications.

---

## 🤝 CONTRIBUTING

Contributions, suggestions, and improvements are welcome.

To contribute:

1. Fork the repository.
2. Create a feature branch.
3. Implement your changes.
4. Add or update relevant tests.
5. Commit and push your changes.
6. Open a Pull Request.

```bash
git checkout -b feature/amazing-feature

git add .

git commit -m "Add amazing feature"

git push origin feature/amazing-feature
```

### Development Guidelines

- Follow TypeScript strict-mode conventions.
- Follow Python PEP 8 guidelines.
- Add tests for new functionality.
- Keep documentation updated.
- Use clear and descriptive commit messages.

---

## 📄 LICENSE

This project is licensed under the MIT License.

See the [LICENSE](LICENSE) file for details.

```text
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

## 🙏 ACKNOWLEDGEMENTS

RAILSETU is made possible by the technologies, services, and communities behind its ecosystem.

- **Indian Railways** — Inspiration for the railway intelligence platform.
- **RailRadar** — Railway live-data integration.
- **Google Gemini, Cloudflare and OpenRouter** — AI inference infrastructure.
- **Next.js, React and FastAPI** — Application development frameworks.
- **SQLAlchemy and PostgreSQL** — Data persistence ecosystem.
- **Open-source community** — Tools, libraries and developer resources.

---

## 👨‍💻 DEVELOPER

<div align="center">

<a href="https://github.com/VetrivelRavichandiran">
  <img src="https://img.shields.io/badge/DEVELOPER-VETRIVEL%20RAVICHANDIRAN-00D9FF?style=for-the-badge&labelColor=10172A" alt="Developer"/>
</a>

<br/><br/>

**Vetrivel Ravichandiran**

Electronics and Communication Engineering  
AI • Software Development • Embedded Systems • Wireless Communication

<br/>

<a href="https://github.com/VetrivelRavichandiran">
  <img src="https://img.shields.io/badge/GitHub-View%20Profile-181717?style=for-the-badge&logo=github" alt="GitHub Profile"/>
</a>

<a href="https://github.com/VetrivelRavichandiran/RAILSETU">
  <img src="https://img.shields.io/badge/PROJECT-RAILSETU-8B5CF6?style=for-the-badge&logo=github&logoColor=white" alt="Project Repository"/>
</a>

</div>

---

<div align="center">

<a href="https://capsule-render.vercel.app/">
  <img src="https://capsule-render.vercel.app/api?type=rect&height=3&color=0:00D9FF,50:8B5CF6,100:00D9FF" width="100%" alt=""/>
</a>

### 🚆 RAILSETU

**Connecting Journeys. Predicting Tomorrow.**

*One platform. Connected intelligence. Smarter railway experiences.*

<br/>

<a href="https://railsetu-amber.vercel.app/">
  <img src="https://img.shields.io/badge/LAUNCH%20LIVE%20PLATFORM-00D9FF?style=for-the-badge&logo=vercel&logoColor=07111F" alt="Launch RAILSETU"/>
</a>

<a href="https://github.com/VetrivelRavichandiran/RAILSETU">
  <img src="https://img.shields.io/badge/EXPLORE%20SOURCE-8B5CF6?style=for-the-badge&logo=github&logoColor=white" alt="Explore Source"/>
</a>

<br/><br/>

[⬆ Back to Top](#railsetu)

<sub>Designed and developed by Vetrivel Ravichandiran · 2026</sub>

</div>
