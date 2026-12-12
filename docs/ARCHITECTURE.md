# RAILSETU — Architecture

**Version:** 1.1.0
**Date:** 2026-12-10

RAILSETU is a modular monolith: a FastAPI backend and a Next.js frontend. The
browser talks to one REST API. Every value the UI shows carries a data source
label, and missing data produces an "unavailable" state, never an invented one.

## 1. Runtime layout

```
┌──────────────────────────────────────────────────────────────┐
│ Frontend — Next.js 15 (App Router), React 19, Tailwind 3.4   │
│ 14 routes: / /auth /passenger /journeys /tracking /pnr /map   │
│            /predict /crowd /community /twin /assistant       │
│            /admin                                            │
│ Shell: RootClient (SystemBar + Header + footer) in layout.tsx │
│ State: Auth context (session + refresh), page-level fetch     │
└─────────────────────────────┬────────────────────────────────┘
                              │ /api/* rewrite (next.config.js)
┌─────────────────────────────▼────────────────────────────────┐
│ Backend — FastAPI 0.115, Python 3.12, Pydantic v2            │
│ /api/v1: auth, users, favorites, railway, pnr, provider,     │
│          tracking, map, predict, crowd, community,           │
│          operations, digital-twin, assistant,                │
│          journeys-notifications, health                      │
│ Middleware: CORS, security headers, per-IP rate limit        │
└─────────────────────────────┬────────────────────────────────┘
                              │ SQLAlchemy 2 async ORM
┌─────────────────────────────▼────────────────────────────────┐
│ Database — SQLite (dev) / PostgreSQL (production target)      │
│ 22 tables. Created by create_all plus idempotent indexes.     │
└──────────────────────────────────────────────────────────────┘
```

External services are optional and are called from the backend only:
RailRadar (schedules, live position, PNR), SMTP (verification mail), OpenAI
(assistant with tool calling).

## 2. Backend modules

| Module | Responsibility |
|---|---|
| `app/core` | Settings, JWT/password security, logging, rate limit and security headers |
| `app/models` | SQLAlchemy models, engine, session factory, `init_db`, `ensure_indexes` |
| `app/schemas` | Request and response validation |
| `app/api` | Route handlers and auth dependencies |
| `app/services` | Domain logic: seed data, providers, tracking, prediction, crowd, community, operations, digital twin, journeys, notifications, assistant, email, cache |

Rules that the code follows:

1. Load relationships with `selectinload` before serialising. A missing eager
   load raises `MissingGreenlet` in async SQLAlchemy, so every serializer path
   got an explicit loader (journey history, notifications, notification centre).
2. Treat database timestamps as UTC. SQLite returns naive values; helpers tag
   them before comparing with `datetime.now(timezone.utc)`.
3. Never fabricate provider data. A missing provider returns 503 or
   `data_status: "unavailable"` with a notice.
4. Authorisation is a dependency (`get_current_user`, `get_current_admin`), not
   a check inside the function body.

## 3. Startup sequence

1. `validate_production_settings()` runs first. In production, a default or
   short `JWT_SECRET_KEY`, or `DEBUG=true`, stops the server with a clear error.
2. `init_db()` runs `create_all` (creates missing tables only) and then
   `ensure_indexes()` which executes `CREATE INDEX IF NOT EXISTS` for the hot
   query paths. An existing database is never dropped or rebuilt.
3. Seed data is loaded on first use of the railway endpoints, idempotently.

## 4. Frontend structure

| Path | Purpose |
|---|---|
| `src/app/*/page.tsx` | One page per route; client components |
| `src/components/*.tsx` | Page implementations and the shared shell |
| `src/lib/auth.tsx` | Auth context: login, register, verify, reset, refresh, logout |
| `src/app/globals.css` | Design tokens and the HUD utilities |
| `tailwind.config.js` | Colour, font and animation scale |

Route guards wait for `isLoading` from the auth context before redirecting. This
prevents the old bug where a signed-in user who opened a protected page was
sent to `/auth` and then bounced to the dashboard.

## 5. Data flow examples

**Sign-in:** `POST /auth/login` → bcrypt check → access token (15 min) + refresh
token row → stored in `localStorage` → every request sends a Bearer header →
expiry triggers one refresh call, then the request is retried.

**Tracking:** `GET /tracking/{number}` → seed route stops → provider status when
configured → `data_status` and `notice` fields → timeline UI. Without a
provider the page shows the timetable and states that live status is
unavailable.

**Digital twin:** `POST /digital-twin/simulate?train_number=&delay_minutes=` →
service computes a baseline timeline and a delayed timeline from stored route
stops → result saved with `SIMULATED` labels → history endpoint returns saved
runs.

**Community:** `POST /community/reports` (auth) → spam guard (one report per
hour) → row with `COMMUNITY` source → `POST /reports/{id}/vote?vote_type=` →
trust score and confirmation state update.

## 6. Authentication and roles

- Passwords: bcrypt.
- Access token: JWT, `sub`, `exp`, `type=access`.
- Refresh token: JWT with a unique `jti`, stored as a row, rotated on use,
  revoked on logout and on password reset.
- Roles: `passenger` and `admin`. Moderation and admin-only actions use
  `get_current_admin`. The `/admin` page shows an access notice to passengers.
- Email verification is required by default. Without SMTP in development the
  code comes back as `dev_code`; production refuses to create accounts until
  SMTP is configured.

## 7. Deployment

Development: `uvicorn app.main:app --host 127.0.0.1 --port 8000` and
`npm run dev` on port 3000.

Production checklist: strong `JWT_SECRET_KEY`, `APP_ENV=production`,
`DEBUG=false`, PostgreSQL `DATABASE_URL`, explicit `CORS_ORIGINS`, HTTPS, Redis
for shared cache and rate limits, and Alembic revisions before the first schema
change. See `docs/KNOWN_LIMITATIONS.md` for what is still missing.
