# RAILSETU — Final Report

**Date:** 2026-12-10 (second verification and hardening pass)
**Baseline:** the existing repository at `D:\RAILSETU`, 175 backend tests passing.

## 1. Original problems found in this pass

The previous pass left several faults that only appear when the app is used with
real data. Each was reproduced before it was fixed.

1. Station search answered 500 for a valid 2-letter station code (`SC`).
2. Journey history answered 500 once a journey had a train linked.
3. Notification list and notification centre had the same lazy-load fault.
4. `/operations/full` answered 500 as soon as one community report existed.
5. The admin page never showed data because it called the API without a session
   token.
6. Signed-in users who opened `/predict`, `/crowd`, `/journeys` or `/passenger`
   were sent to `/auth` and then bounced to the dashboard.
7. Community reports stayed empty for signed-in users because the list loaded
   before the token and never reloaded.
8. The admin page was reachable and usable by any signed-in passenger.
9. A saved journey could be created, toggled and completed, but never removed.

## 2. Bugs fixed

| Defect | Fix | Regression test |
|---|---|---|
| 500 on `stations?q=ND` | Station code validation allows 2–10 letters | `test_search_stations_short_code` |
| 500 on journey history | Eager load train, its stations and stops | `test_journey_history_with_train_route` |
| 500 on notifications and centre | Same eager load on the notification train | `test_notifications_with_train` |
| 500 on operations full | `_as_utc()` tags naive DB times before comparison | `test_operations_full_with_community_report` |
| Admin page empty | Sends the bearer token, shows a clear error and a retry button | Browser re-check |
| Bounce to `/auth` | Guards wait for the stored session (`isLoading`) | Browser re-check on all four routes |
| Empty community list | Effect depends on `token` and reloads when it arrives | Browser re-check |
| Admin page open to passengers | Admin role check with an access notice | Browser re-check |
| No journey removal | `DELETE /journeys-notifications/saved/{id}` plus a trash control | `test_delete_saved_journey`, `test_delete_journey_requires_sign_in` |

## 3. Hardening and improvements

- **Production start guard.** The server refuses to start when `APP_ENV=production`
  and `JWT_SECRET_KEY` is the default or shorter than 32 characters, or when
  `DEBUG=true`. Five tests cover the accepted and rejected combinations.
- **Indexes on existing databases.** `ensure_indexes()` runs
  `CREATE INDEX IF NOT EXISTS` for nine hot query paths at startup. Verified in
  the development database: `ix_community_reports_category`,
  `ix_notifications_user_read`, `ix_snapshots_captured_at`,
  `ix_journey_history_user_done` and others are present. No table was dropped or
  rebuilt.
- **Admin page access notice** for non-admin accounts, with a link back to the
  dashboard.
- **Journey delete** with a confirmation dialog and an empty state.

## 4. Frontend changes

- `OperationsPage`: sends the session token, waits for auth, admin-only notice,
  error message with a Try again button.
- `PredictionPage`, `CrowdPage`, `SmartJourneysPage`, `PassengerDashboard`: wait
  for `isLoading` before redirecting; no more false bounce.
- `CommunityPage`: reloads reports when the session arrives; signed-out visitors
  are told to sign in instead of seeing "No reports yet".
- `SmartJourneysPage`: new delete control on each saved journey.
- All pages re-checked at 390 px wide: no horizontal overflow, mobile menu
  opens and navigates.

No page was rewritten and no working feature was removed.

## 5. Backend changes

- `app/schemas/__init__.py`: station code pattern accepts 2 letters.
- `app/services/journeys.py`: journey history eager loads the full train graph.
- `app/api/journeys_notifications.py`: notifications and centre eager load the
  train graph; new delete endpoint for saved journeys.
- `app/services/operations.py`: `_as_utc()` normalises stored timestamps.
- `app/core/config.py`: `validate_production_settings()`.
- `app/models/database.py`: `ensure_indexes()` and the index list.
- `app/main.py`: calls the production guard before the database starts.

## 6. Database changes

- No table, column or record was deleted or altered by this pass.
- Nine indexes were added safely with `IF NOT EXISTS`.
- Test rows created by earlier smoke runs are listed, not removed, in
  `docs/TEST_DATA_CLEANUP_REPORT.md`. One saved journey (id 6) was removed during
  the final browser check of the new delete feature.

## 7. API integrations and AI

Unchanged in this pass. RailRadar, PNR, SMTP and OpenAI remain implemented and
documented in `docs/API_INTEGRATIONS.md`. No credential is available here, so
live success paths stay unverified. The UI states this on every affected screen:
tracking shows `data_status: "unavailable"`, PNR answers 503 with setup steps,
the assistant returns a configuration notice.

## 8. Security

- Production cannot start with the default JWT secret or with SQL debug logging
  on.
- Admin page is role-gated in the UI; moderation is already admin-gated in the
  API.
- No secret was added to the frontend or to documentation.
- Known gaps are unchanged: tokens in `localStorage`, no CSP, in-process rate
  limit.

## 9. Tests and verification

| Check | Result |
|---|---|
| Backend suite | **182 passed**, 0 failed, 167.8 s |
| TypeScript | `npx tsc --noEmit` exit 0 |
| Production build | `npm run build` exit 0 |
| Dev routes | All main routes return 200 |
| Browser flows | Sign-in, sign-out, restore, guard, search, tracking, prediction, PNR notice, journey save/delete, report create/vote, admin notice, assistant notice |
| Console and network | No JavaScript error and no failed request on any route |
| Mobile 390 px | No horizontal overflow on any main page |
| Indexes | Present in the development database |

Full detail is in `docs/TESTING_REPORT.md`.

## 10. Still requires credentials

| Service | Needed |
|---|---|
| RailRadar live status, schedules, PNR | `RAILRADAR_API_KEY` |
| OpenAI assistant | `OPENAI_API_KEY`, `OPENAI_MODEL` |
| Real verification mail | `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM` |

Run `backend/scripts/verify_integrations.py` after adding them.

## 11. Deployment readiness

- Development: runs on SQLite, all tests green, every page loads.
- Staging or demo: ready, with honest unavailable states for live data.
- Production: **not signed off**. Needed first: PostgreSQL with Alembic
  revisions, tokens in httpOnly cookies with a CSRF design, Redis for rate limit
  and cache, and live verification of RailRadar, OpenAI and SMTP.

## 12. How to run

```bash
cd backend
./venv/Scripts/python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000

cd frontend
npm run dev
```

Open `http://127.0.0.1:3000`.
