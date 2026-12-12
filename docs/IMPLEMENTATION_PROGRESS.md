# RAILSETU — Implementation Progress

**Project:** RAILSETU — Connecting Journeys. Predicting Tomorrow.
**Last Updated:** 2026-12-10

## Phase Status Summary

| Phase | Status | Notes |
|---|---|---|
| 0 — Discovery & Environment Audit | ✅ Complete | Repos audited, architecture decided |
| 1 — Application Foundation | ✅ Complete | Backend + Frontend foundation built |
| 2 — Database & Core Railway Domain | ✅ Complete | Schema, models, seed data implemented |
| 3 — Authentication & Passenger Experience | ✅ Complete | Auth, dashboard, favorites implemented |
| 4 — Train Discovery & Data Integration | ✅ Complete | Provider abstraction, caching, retry, API endpoints |
| 5 — Real-Time Train Tracking | ✅ Complete | Tracking manager, WebSocket, timeline API |
| 6 — Unified Railway Intelligence Map | ✅ Complete | Map data service, station/train/route endpoints |
| 7 — Predictive ETA & Delay Intelligence | ✅ Complete | Statistical prediction engine, evaluation |
| 8 — CrowdSense | ✅ Complete | Crowd estimation, reports, hotspots, alerts |
| 9 — Community Intelligence | ✅ Complete | Reports, voting, trust scoring, moderation |
| 10 — Operations Intelligence Centre | ✅ Complete | Network analytics, delays, stations, alerts |
| 11 — Railway Digital Twin | ✅ Complete | Delay simulation engine, propagation model |
| 12 — OpenAI Railway Assistant | ✅ Complete | AI assistant with 12 backend tools |
| 13 — Smart Journeys & Notifications | ✅ Complete | Journey management, tracking subs, notifications, preferences |
| 14 — Full System Integration | ⏳ In Progress | E2E integration, security & performance checks |
| 15 — Final Polish & Release | ⏳ Pending | Release prep |
| 16 — Integrity, Safety & Production Pass | ✅ Complete | See section below |
| 17 — RailRadar & OpenAI Integration | ✅ Complete (keys pending) | See section below |
| 18 — Accounts & Email Verification | ✅ Complete (SMTP pending) | See section below |
| 19 — Full Runtime Verification & Hardening | ✅ Complete | See section below |

---

## Phase 19 — Full Runtime Verification & Hardening ✅ (2026-12-10)

### Bugs found by running the app and fixed
- [x] Station search returned 500 for valid 2-letter codes (`SC`). Schema now allows 2-10 letters.
- [x] Journey history returned 500 when a train was linked. Train stops and stations are eager loaded.
- [x] `/journeys-notifications/notifications` and `/centre` had the same lazy-load fault. Fixed.
- [x] `/operations/full` returned 500 once any community report existed (naive vs aware UTC time). Fixed with `_as_utc`.
- [x] `/admin` never loaded: it called the API without the session token. Now sends the token.
- [x] Signed-in users were bounced from `/predict`, `/crowd`, `/journeys`, `/passenger`
      because the guard ignored `isLoading`. All four wait for the session now.
- [x] Community reports loaded before the token and stayed empty. Reloads when the token arrives.
- [x] `/admin` is now restricted to the admin role in the UI; passengers see an access notice.
- [x] Saved journeys can be deleted: new `DELETE /journeys-notifications/saved/{id}` and a trash control.

### Hardening added
- [x] Startup refuses production with a default/short `JWT_SECRET_KEY` or `DEBUG=true`.
- [x] `ensure_indexes()` adds hot-path indexes with `CREATE INDEX IF NOT EXISTS` on every start.
- [x] New tests: 5 startup/index tests and 2 journey-delete tests.

### Verified in a real browser
- [x] All 14 routes load with no failed request and no console error.
- [x] Sign-in, sign-out, session restore, protected-route redirect.
- [x] Train search, tracking route, ETA predictions, PNR unavailable message.
- [x] Journey save/delete, report create, report vote, admin guard.
- [x] No horizontal overflow at 390 px wide on every main page; mobile menu opens and navigates.

---

## Phase 18 — Accounts & Email Verification ✅ (2026-12-10)

### Completed
- [x] `EmailVerification` model: keyed code hash, expiry, attempts, resend time
- [x] `POST /auth/register` creates the account and emails a 6 digit code, no tokens
- [x] `POST /auth/verify-email` checks the code and issues tokens
- [x] `POST /auth/resend-verification` with 60 second cooldown and generic reply
- [x] Login refuses unverified accounts with a clear message
- [x] Existing accounts without a verification row keep working (grandfathered)
- [x] SMTP delivery service (`app/services/email.py`), no new dependency
- [x] Development fallback shows the code; production refuses until SMTP is set
- [x] Auth page rebuilt: tabs, confirm password, show/hide, verify step, resend countdown
- [x] Session persists across reloads; refresh only clears on 401/403; tabs stay in sync
- [x] Password reset by email: `POST /auth/forgot-password` and `POST /auth/reset-password`
- [x] Reset revokes all refresh tokens; reply does not reveal account existence
- [x] Tests run against `test_railsetu.db`, so the development database is safe
- [x] Tests: 171 passed (8 new auth tests, fixture now verifies email)

### Verified
- API flow with curl: register 201, login-before-verify 403, wrong code 400,
  right code 200, `/users/me` 200, login after verify 200, refresh 200
- Browser flow: sign-up → code 374578 shown in dev → verify → dashboard,
  reload keeps the session, logout, sign-in with the same password works
- Stored row: code_hash length 64, attempts 0, verified_at set
- Browser reset flow: Forgot password → dev code 833869 → new password →
  "Password changed" → sign in with the new password → dashboard

### Pending
1. Add real SMTP credentials to `backend/.env` to send actual email.
2. Password reset by email (not built yet).
3. Rate-limit login attempts per account (only a global IP limit exists).

---

## Phase 17 — RailRadar & OpenAI Integration ✅ (2026-12-10)

### Completed
- [x] RailRadar adapter rewritten to the real `/v1` contract (`lookup/search/*`,
      `trains/{n}`, `trains/{n}/live`) with the `{success, data, meta}` envelope
- [x] Bearer + `X-Api-Key` auth, rate-limit header tracking, typed 401/404/429/5xx errors
- [x] `isLive: false` positions are labelled as unavailable with an estimate notice
- [x] PNR uses RailRadar `GET /v1/pnr/{pnr}` when no custom provider is set; 502/503/504 mapping
- [x] PNR page shows train, journey, chart and passenger rows instead of raw JSON
- [x] OpenAI tool-call follow-up keeps `tool_calls` in the assistant message (API requirement)
- [x] OpenAI client timeout/retry set; errors return the type only, never the key
- [x] Tracking and provider endpoints degrade to 503/unavailable instead of 500 on provider errors
- [x] `backend/.env` created with empty keys and a random JWT secret; `env.example` updated
- [x] `scripts/verify_integrations.py` checks both services and masks keys
- [x] `docs/API_INTEGRATION.md` added; setup guide rewritten with real endpoints
- [x] Backend suite: 163 passed. Frontend build: compiled, 15 routes

### Verified against the real endpoints (no key)
- `GET https://api.railradar.in/v1/lookup/search/stations?q=NDLS` → 401 (host and path live)
- `GET https://api.openai.com/v1/models` → 401
- PNR with an invalid RailRadar key → 502 "PNR provider rejected the API key"
- Tracking with an invalid key → 200, `data_status: "unavailable"`; `/status` → 503

### Pending
1. Add the real keys to `backend/.env` and run `scripts/verify_integrations.py`.
2. Alembic revisions; remove the duplicate vote model and journey router.
3. httpOnly cookies and a CSP.
4. Redis for cache, rate limit and multi-worker WebSocket fan-out.

---

## Phase 16 — Integrity, Safety & Production Pass ✅ (2026-12-10)

### Completed
- [x] Full repository audit written to `RAILSETU_AUDIT.md`
- [x] Refresh tokens now carry a unique `jti`; same-second logins no longer collide
- [x] Demo provider no longer invents live positions; API reports `data_status: "unavailable"`
- [x] Tracking page reads the real API, shows live vs unavailable, refreshes every 60 s
- [x] `RootClient` shell moved into `app/layout.tsx`; every route has header and footer
- [x] Header and hero auth links point to the existing `/auth` page
- [x] Client refresh-token rotation added (sessions survive past 15 minutes)
- [x] Dashboard quick-action colour classes made static
- [x] Snapshot persistence uses `async_session_factory` and the correct `DataSource`
- [x] Added `GET /api/v1/railway/trains-between`
- [x] Added `GET /api/v1/pnr/{pnr}` and the `/pnr` page, with honest 503 when unconfigured
- [x] Added rate-limiting and security-header middleware
- [x] `env.example` documents every setting
- [x] Landing page rewritten with honest content (no invented statistics)
- [x] Backend suite: 151 passed. Frontend build: compiled, 15 routes

### Pending / next exact steps
1. Add Alembic revision files and switch startup from `create_all` to migrations.
2. Remove the duplicate `ReportVote` model and the duplicate journey router, with a data migration.
3. Move JWT storage to httpOnly cookies and add a CSP.
4. Test `RailRadarProvider`, the PNR provider and the OpenAI tool loop with real credentials.
5. Add Redis for cache, rate limit and multi-worker WebSocket fan-out.
6. Add an interchange-capable journey planner when a verified connection dataset exists.

---

## Phase 0 — Discovery & Environment Audit ✅

### Completed
- Extracted and audited all 3 reference repositories:
  - RailTrack Live (Express + React + Prisma)
  - MapMyTrain (FastAPI + Next.js + PostGIS)
  - TrainRadar (NestJS + Next.js + Redis GEO)
- Created `docs/REPOSITORY_AUDIT.md` with detailed analysis
- Created `docs/TECHNOLOGY_DECISIONS.md` with stack selection rationale
- Verified environment: Python 3.11, Node 22, no Docker/Postgres (SQLite fallback)

### Key Decisions
- FastAPI backend over NestJS (simpler modular monolith, Python for ML)
- Next.js 15 + TypeScript + Tailwind frontend
- SQLite for dev (no Docker/Postgres in sandbox), PostgreSQL-ready for production
- JWT auth (access + refresh tokens)
- Native WebSockets (JSON frames)

---

## Phase 1 — Application Foundation ✅

### Backend (FastAPI)
- Modular package structure: `core/`, `models/`, `schemas/`, `api/`, `services/`
- SQLAlchemy 2.0 async + SQLite/PostgreSQL support
- Pydantic v2 validation
- JWT authentication (bcrypt passwords)
- CORS, structured logging, health endpoints
- API versioning (`/api/v1`)

### Frontend (Next.js 15)
- App Router with TypeScript
- Tailwind CSS with custom RAILSETU design tokens
- Auth context with JWT storage
- Responsive header/navigation
- Design system: midnight navy, cyan, violet palette

### Infrastructure
- `.env.example`, `.gitignore`
- `pytest.ini`, `requirements.txt`, `package.json`
- Development startup commands

### Tests
- Backend: pytest with async fixtures (18 tests, 16 passing)
- Frontend: Vitest configured

---

## Phase 2 — Database & Core Railway Domain ✅

### Database Entities
- Users, RefreshTokens, Roles
- Stations, Trains, RouteStops
- TrainStatusSnapshots
- FavoriteTrains, FavoriteStations
- Journeys, CommunityReports
- Notifications, Predictions
- SimulationScenarios, ProviderConfigs

### Features
- Foreign keys, constraints, indexes
- Unique constraints (user+train, user+station)
- UTC timestamp handling
- Data provenance enum (official, third_party, community, ai_predicted, estimated, simulated)

### Seed Data
- 25 major Indian stations with verified codes and coordinates
- 8 verified trains with full routes
- Clearly labeled as SEED/DEMONSTRATION data

### Tests
- Schema validation tests
- CRUD tests
- Seed data tests
- Search tests (stations, trains)

---

## Phase 3 — Authentication & Passenger Experience ✅

### Authentication
- Registration (email, username, password, full_name)
- Login (email/username + password)
- Logout (refresh token revocation)
- Token refresh (rotation)
- Password change
- Protected routes (JWT middleware)
- Role-based access (passenger, admin)

### Passenger Dashboard
- User profile display
- Saved trains list
- Saved stations list
- Recent journeys
- Unread notifications count
- Train/station search with results
- Add/remove favorites

### User Settings
- Profile update (full_name, email)
- Password change

### Tests
- Registration (success, duplicate, invalid)
- Login (success, invalid)
- Protected route access
- Unauthorized rejection
- Profile persistence
- Favorite persistence
- Dashboard data retrieval

---

## Known Issues

1. **No PostgreSQL/Redis in sandbox** — Using SQLite + in-memory; production config ready
2. **Provider API tests require live RailRadar credentials** — Provider contract tests use fixtures; live tests need API key
3. **OpenAI API key not configured** — Assistant runs in demo mode without key; full functionality requires OPENAI_API_KEY in .env

---

## Next Actions

1. Complete Phase 14 (Full System Integration & Hardening)
2. Final polish and release (Phase 15)
3. Package final deliverable as downloadable zip

## Phase 20 — Assistant, Digital Twin 3D, .env (2026-12-10)

- Assistant: live-provider running status first (only when `is_live`), then stored snapshot; ETA falls back to last stop; memory capped at 20 turns / 100 conversations (`_remember()`); input limit 2000 chars; nested-load warning fixed.
- Digital Twin: pointer tilt (`perspective 1200px`, `preserve-3d`, train at `translateZ(46px)`, motes at `translateZ(18px)`, glow reflection, respects `prefers-reduced-motion`); new SVG "3D delay profile" corridor (pillars with top/side faces, height = simulated delay). CSS only, no new library. All data from `result.simulated_timeline`.
- `.env`: rebuilt at `backend/.env` (31 settings with comments), existing `JWT_SECRET_KEY` kept. Fingerprint check only; no secret printed.
- Tests: 188 passed. `tsc` = 0.
