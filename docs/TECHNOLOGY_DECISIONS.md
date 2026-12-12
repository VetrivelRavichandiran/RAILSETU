# Technology Decisions — RAILSETU

## Decision Date
2026-12-09

## Executive Summary

RAILSETU will be built as a **modular monolith** with a **FastAPI backend** and **Next.js frontend**, using **PostgreSQL + PostGIS** for data, **SQLite** as the default dev database (with PostgreSQL support for production), and **JWT-based authentication**. This stack balances engineering rigor, development velocity, and deployment simplicity within the available sandbox environment.

---

## Key Decisions

### 1. Backend: FastAPI (Python) over NestJS

**Decision:** FastAPI with modular package structure.

**Rationale:**
- MapMyTrain demonstrates FastAPI + asyncpg + PostGIS works well for railway tracking
- Python enables the ML/prediction engine (Phases 7-8) without a language switch
- Async support via `asyncpg` for database, `httpx` for provider calls
- Pydantic v2 for validation and schema definition
- Simpler than NestJS for a modular monolith; no DI container overhead
- Excellent OpenAPI auto-docs out of the box

**Trade-off:** Single-language backend (Python) vs Node.js ecosystem richness. Python is sufficient for all required functionality.

---

### 2. Frontend: Next.js 15 (App Router) + TypeScript + Tailwind

**Decision:** Next.js 15 with App Router, React 19, TypeScript, Tailwind CSS.

**Rationale:**
- TrainRadar and MapMyTrain both use Next.js successfully
- App Router enables server components for data-heavy pages
- Built-in routing, image optimization, API routes for proxying
- Tailwind for rapid, consistent styling with design tokens
- TanStack Query for server-state management
- Framer Motion for restrained micro-interactions

**Trade-off:** Next.js SSR complexity vs pure SPA. We use SSR where it helps (SEO, initial load) and client components for interactivity.

---

### 3. Database: PostgreSQL + PostGIS (production), SQLite (dev default)

**Decision:** SQLAlchemy 2.0 + Alembic. SQLite for zero-config development; PostgreSQL + PostGIS for production and spatial queries.

**Rationale:**
- MapMyTrain proves PostGIS schema works for railway spatial data
- SQLite requires no external service — critical for sandbox environment without Docker/Postgres
- SQLAlchemy supports both dialects transparently
- Alembic migrations work for both
- PostGIS enabled when available (spatial indexes, ST_Distance queries)

**Trade-off:** SQLite lacks PostGIS spatial functions. Spatial queries degrade to Python-side filtering in dev; production uses native PostGIS.

---

### 4. Authentication: JWT (access + refresh) over Cookie Sessions

**Decision:** Bearer JWT access tokens (15 min) + HTTP-only refresh tokens (7 days), stored in memory on frontend.

**Rationale:**
- Stateless, works across API/frontend boundaries cleanly
- Simpler than session stores for a modular monolith
- Refresh token rotation for security
- bcrypt password hashing (via passlib)
- Role-based access control (passenger, admin)

**Trade-off:** JWT revocation is harder than session invalidation. Mitigated by short access token TTL and refresh token blacklist.

---

### 5. Real-time: WebSockets (FastAPI native) over Socket.IO

**Decision:** Native FastAPI WebSocket endpoints with JSON frames.

**Rationale:**
- MapMyTrain's binary protocol is optimal but adds complexity; JSON is sufficient for Phase 1-3 scope
- Native WebSocket support in Starlette/FastAPI — no extra dependency
- Simpler reconnection logic on frontend
- Can upgrade to binary later if performance demands

**Trade-off:** JSON frames larger than binary. Acceptable for train tracking update frequencies (30-60s).

---

### 6. Mapping: Leaflet (dev) / MapLibre GL JS (production target)

**Decision:** Leaflet + React-Leaflet for initial phases (simpler, no build complexity), with MapLibre GL JS as the production target.

**Rationale:**
- Leaflet works without tile server setup; OpenStreetMap tiles are freely available
- MapLibre GL JS requires more configuration; defer to later phases
- Both support custom markers, polylines, popups

**Trade-off:** Leaflet is less performant for thousands of markers. Viewport culling mitigates this.

---

### 7. State Management: TanStack Query + Zustand

**Decision:** TanStack Query for server state (API data), Zustand for client state (UI, selected train, map viewport).

**Rationale:**
- TrainRadar uses this exact combination successfully
- TanStack Query handles caching, refetching, stale-time automatically
- Zustand is minimal and avoids Redux boilerplate

---

### 8. Testing: pytest (backend) + Vitest (frontend) + Playwright (E2E)

**Decision:** pytest with pytest-asyncio for backend; Vitest for frontend unit tests; Playwright for E2E.

**Rationale:**
- MapMyTrain uses pytest effectively
- FastAPI TestClient for API tests
- SQLite test database with fresh schema per test session
- Frontend component tests with Vitest + Testing Library

---

### 9. Provider Integration: RailRadar API (primary) with Mock fallback

**Decision:** RailRadar (https://railradar.in/docs) as the documented provider; Mock provider for demo/testing without credentials.

**Rationale:**
- RailTrack Live documents RailRadar as a safe, documented API
- Mock provider enables full testing without external dependencies
- Provider abstraction allows swapping providers later

---

### 10. Design System: Custom RAILSETU tokens

**Decision:** Custom design tokens inspired by TrainRadar's radar palette, adapted to RAILSETU brand (midnight navy, electric cyan, intelligent blue, violet accents).

**Rationale:**
- TrainRadar's token system is well-structured
- Original branding required (not a clone)
- Tailwind config extends with custom tokens

---

## Dependencies Summary

| Layer | Technology | Version Target |
|---|---|---|
| Backend | FastAPI | 0.115+ |
| Backend | SQLAlchemy | 2.0+ |
| Backend | Alembic | 1.13+ |
| Backend | asyncpg | 0.30+ |
| Backend | Pydantic | 2.10+ |
| Backend | python-jose | 3.3+ (JWT) |
| Backend | passlib[bcrypt] | 1.7+ |
| Backend | httpx | 0.28+ |
| Backend | pytest | 8.3+ |
| Frontend | Next.js | 15+ |
| Frontend | React | 19+ |
| Frontend | TypeScript | 5.6+ |
| Frontend | Tailwind CSS | 3.4+ |
| Frontend | @tanstack/react-query | 5+ |
| Frontend | zustand | 5+ |
| Frontend | leaflet + react-leaflet | latest |
| Frontend | framer-motion | 11+ |
| Frontend | recharts | 2+ |
| Frontend | vitest | 2+ |

## Environment Constraints (Sandbox)

- **No Docker** — application runs directly with Python/Node
- **No PostgreSQL service** — SQLite used by default; PostgreSQL supported if available
- **No Redis** — in-memory caching for dev; Redis supported if available
- **Node 22, Python 3.11** available
- **700GB+ workspace** available

These constraints favor SQLite + in-memory defaults with production-ready configuration for PostgreSQL/Redis.
