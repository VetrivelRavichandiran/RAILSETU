# RAILSETU — Repository Audit

Audit date: 2026-12-10
Scope: the existing repository at `D:\RAILSETU` (backend, frontend, docs).

## 1. Existing architecture

| Layer | Technology | Notes |
|---|---|---|
| Frontend | Next.js 15.1 (App Router), React 19, TypeScript, Tailwind 3.4 | 14 routes; pages are client components wrapped by a `RootClient` shell |
| Backend | FastAPI 0.115, Python 3.12, Pydantic v2 | 16 API modules under `/api/v1` |
| Data | SQLAlchemy 2 async ORM, SQLite (`aiosqlite`) in dev | PostgreSQL driver (`asyncpg`) installed, not exercised |
| Auth | JWT access (15 min) + refresh token rows in DB, bcrypt hashes | GitHub-style bearer tokens stored in `localStorage` |
| AI | OpenAI chat completions with 12 backend tools | Optional; falls back to a demo notice |
| Provider | `RailwayProvider` abstraction + registry, cache, retry, circuit breaker | `RailRadarProvider` (needs key) and `MockRailwayProvider` |

Request flow: browser → Next.js rewrite `/api/*` → FastAPI → SQLAlchemy → SQLite.

## 2. Existing features

Auth (register/login/refresh/logout), user profile, passenger dashboard, favourites
(trains/stations), journeys, train search, station search, train route, provider
health, tracking timeline + WebSocket, map data, delay/ETA prediction, crowd
estimates, community reports with voting and moderation, operations overview,
digital-twin simulation, AI assistant, saved journeys, tracking subscriptions,
notifications and preferences.

## 3. Working features (verified)

- Backend boots, creates tables, seeds 25 stations and 8 trains.
- Frontend production build succeeds (14 routes + PNR).
- 151 backend tests pass after this audit's fixes (up from 142 pass / 1 fail).
- Auth: register, login, duplicate rejection, profile update, RBAC dependency.
- Train/station search, train route, trains-between (added), station 404 handling.
- Community reports, voting, operations, digital twin, prediction, crowd endpoints.
- Map data endpoint and provider health.

## 4. Broken or misleading features found

1. **Refresh token collision (real bug).** `create_refresh_token` used only
   `sub` and `exp`. Two logins inside one second produced an identical JWT and
   failed on `UNIQUE(refresh_tokens.token)`. `test_auth.py::test_login` failed
   because of it.
2. **Fabricated live tracking (integrity bug).** `MockRailwayProvider.get_train_running_status`
   returned a random station, random coordinates and a random delay and labelled
   it `moving`. `/api/v1/tracking/{n}/status` served that as live status.
3. **Frontend invented status.** `TrackingPage.selectTrain` set
   `status: "moving"` in the browser and never called the tracking API.
4. **Fake landing statistics.** "13,000+ trains tracked", "50K+ daily users" and
   similar numbers had no data behind them.
5. **Broken navigation links.** `/auth/login` and `/auth/register` did not exist
   (404) but were linked from the header and hero.
6. **Landing page had no shell.** `/` and `/journeys` did not render the header
   or footer because only some pages wrapped `RootClient`.
7. **Expired sessions.** The access token lives 15 minutes and the refresh token
   was stored but never used; API calls started to fail after 15 minutes.
8. **Broken styling class.** `text-${a.color}-400` on the dashboard was built at
   runtime, so Tailwind never generated it.
9. **Wrong enum write.** `_persist_snapshot` wrote `TrainStatus.UNKNOWN` into the
   `DataSource` column and opened a session with `get_db().__anext__()`.
10. **No rate limiting, no security headers, no PNR module, no source-pair search.**

## 5. Missing features (before this work)

- PNR enquiry (validation, provider integration, honest unavailability).
- Train search between two stations.
- Rate limiting and standard security headers.
- Token refresh on the client.
- Documented environment template for OpenAI, PNR and CORS settings.

## 6. Technical weaknesses

- `backend/app/models/railway.py` defines both `ReportVote` and
  `CommunityReportVote` with overlapping purpose; the schema is duplicated.
- The in-memory provider cache and rate limiter do not work across several
  workers. Redis is needed for that.
- `MockRailwayProvider` route data disagrees with seed data for some trains.
- Two routers (`favorites.py`, `journeys_notifications.py`) both save journeys.
- Error responses use the FastAPI `detail` shape only; there is no error code.
- Frontend pages repeat fetch/loading/error code; there is no shared API client.
- No Alembic migration is committed, although `alembic` is a dependency.

## 7. API limitations

- Live running status needs `RAILRADAR_API_KEY`; without it the API reports
  `data_status: "unavailable"` and no position. Estimated provider positions
  (`isLive: false`) are reported as unavailable, not as live.
- PNR data needs `RAILRADAR_API_KEY`, or `PNR_API_URL` with `PNR_API_KEY`.
- AI answers need `OPENAI_API_KEY`; without it the assistant returns a notice.
- The RailRadar adapter follows the real `/v1` contract; live calls were not
  run because no key was configured in this repository.
- No seat availability, fare, coach or platform-live data source is integrated.
- Journey planning returns direct trains only; no interchange search.
- WebSocket updates only run while a client is connected, and need a live
  provider to produce data.

## 8. Database issues

- `create_all` is used instead of migrations; schema changes need a manual reset.
- SQLite stores timestamps without timezone; code normalises them by hand.
- No index on `community_reports.category` or `created_at`.
- `Train.departure_time`/`arrival_time` are duplicated with route stop times and
  are always null in seed data.

## 9. Security concerns

- JWT secret defaults to a development string and only a warning is absent; a
  production start with the default secret is possible.
- Access and refresh tokens are stored in `localStorage`, so XSS would expose
  them. No CSP is set.
- `DEBUG` defaults to `true`, which enables SQL echo in logs.
- No login throttling beyond the new global IP limit.
- PNR is personal data; the endpoint is unauthenticated by design but the
  provider response is passed through unchanged.

## 10. Recommended improvements (not all done)

- Move tokens to httpOnly cookies and add a strict CSP.
- Refuse to start in production with the default JWT secret.
- Remove the duplicate vote table and the duplicate journey routers.
- Add Alembic revisions for every schema change.
- Add Redis for cache, rate limit and cross-worker WebSocket fan-out.
- Add a shared frontend API client with retry and typed errors.
- Add seat/fare integration only with a licensed provider.

## 11. Verification method

- `pytest tests -q` in `backend/` (151 passing tests, 16 files).
- `npm run build` in `frontend/`.
- Manual review of every route and API module listed above.
- No live railway provider or OpenAI key was available, so live-data paths were
  verified only for their "unavailable" behaviour.

---

## 12. Re-audit — 2026-12-10 (second pass, findings and fixes)

This pass ran the application, not only the tests. Each item below was
reproduced first, then fixed, then covered by a regression test or a browser
re-check.

| # | Finding | Root cause | Fix | Evidence |
|---|---|---|---|---|
| 1 | `GET /railway/stations?q=ND` returned 500 | `StationResponse.code` required 3+ letters; the seed set has `SC` | Allow 2–10 letters | `test_search_stations_short_code` |
| 2 | `GET /journeys-notifications/history` returned 500 once a journey had a train | `JourneyHistory.train` loaded without its stations/stops | Nested `selectinload` | `test_journey_history_with_train_route` |
| 3 | Notifications and `/centre` had the same fault | `Notification.train` loaded alone | Nested `selectinload` | `test_notifications_with_train` |
| 4 | `/operations/full` returned 500 once any report existed | naive DB timestamp subtracted from aware UTC `now` | `_as_utc()` helper | `test_operations_full_with_community_report` |
| 5 | `/admin` always showed "Failed to load" | fetch sent no Authorization header | Use auth token; clear error and retry button | Browser: page renders KPI data |
| 6 | Signed-in users bounced from `/predict`, `/crowd`, `/journeys`, `/passenger` | guard ran before the stored session loaded | Wait for `isLoading` | Browser: each route stays |
| 7 | Community list stayed empty for signed-in users | list fetched before the token and never refetched | Add `token` to the effect deps | Browser: reports appear |
| 8 | `/admin` visible to passengers | no role check in the page | Admin-only notice | Browser: notice shown |
| 9 | Saved journeys could not be removed | no delete route or control | `DELETE /saved/{id}` + trash button | `test_delete_saved_journey` |
| 10 | Production could start with a default JWT secret or debug on | no startup validation | `validate_production_settings()` | 5 tests in `test_phase19_startup.py` |
| 11 | Hot query paths had no index on existing databases | `create_all` never adds indexes to old tables | `ensure_indexes()` with `IF NOT EXISTS` | index test |

Areas re-checked and found correct: auth and refresh rotation, protected route
redirect when signed out, train search and route, timetable tracking with honest
unavailable state, ETA predictions with confidence, PNR unconfigured message,
digital twin simulation and history, map labels and layers, community create and
vote, journey save/complete/delete, operations data once authorised, mobile
header menu, no horizontal overflow at 390 px on all 14 routes.

Remaining known gaps are unchanged and listed in `docs/KNOWN_LIMITATIONS.md`:
no live RailRadar/OpenAI/SMTP credentials were available, no Alembic revisions,
tokens stay in `localStorage`, and one legacy `report_votes` table is unused.
