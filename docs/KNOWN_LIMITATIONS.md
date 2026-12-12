# RAILSETU — Known Limitations

**Last Updated:** 2026-12-10

These are real, verified limitations. Each one states what the app does instead,
so no screen promises data it cannot get.

## 1. Data and providers

| Limitation | Behaviour now | To enable |
|---|---|---|
| No live train position | Tracking shows the timetable route and `data_status: "unavailable"` with a notice. No position is invented. | Set `RAILRADAR_API_KEY` in `backend/.env` |
| PNR enquiry needs a provider | `/api/v1/pnr/{pnr}` answers 503 with setup steps; the page shows that message. | `RAILRADAR_API_KEY`, or `PNR_API_URL` + `PNR_API_KEY` |
| No seat availability, fare, coach or live platform data | These fields are not shown at all. | A licensed source must be integrated first |
| No interchange journey planning | `trains-between` returns direct trains only. | A verified connection dataset |
| RailRadar positions are not official Indian Railways data | Positions are labelled as third-party. `isLive: false` results are shown as unavailable, not live. | — |
| Seed data is a fixed demonstration set | 25 stations and 8 trains, labelled as stored timetable data. | Import a licensed timetable |

## 2. AI assistant

Without `OPENAI_API_KEY` the assistant answers with a configuration notice and
points to the pages that work. With a key it uses twelve backend tools, and its
answers are grounded in API results. Live OpenAI calls were **not** verified in
this repository because no key was available.

## 3. Email

Verification and reset codes are generated, hashed, limited and expired
correctly. Without `SMTP_*` settings the development API returns `dev_code` and
logs it. Real mail delivery was **not** verified: no SMTP account exists here.
Production account creation returns 503 until SMTP is configured.

## 4. Production readiness

- **Sessions live in `localStorage`.** An XSS bug would expose tokens. Moving to
  httpOnly cookies needs a CSRF design and a cookie-aware API client.
- **No Alembic revisions.** Tables are created with `create_all`, and hot-path
  indexes are added with `CREATE INDEX IF NOT EXISTS`. A schema change still
  needs a migration before it can be deployed safely.
- **In-process rate limit and cache.** Both work per worker. Several workers
  need Redis.
- **SQLite in development.** PostgreSQL is configured but not exercised here.
- **Duplicate legacy table.** `report_votes` remains in the schema; the code
  uses `community_report_votes`. Removing the old table needs a migration.
- **Two journey routers.** `favorites/journeys` and
  `journeys-notifications/saved` both manage journeys. The UI uses the second.

## 5. Verification gaps

These paths were not run against the real service, so they are unproven end to
end:

1. RailRadar live position, schedule, search and PNR with a valid key.
2. OpenAI tool calling with a valid key and billing.
3. SMTP delivery to a real inbox.
4. PostgreSQL runtime (SQLite was used for every test).
5. Multi-worker behaviour of the rate limiter and cache.

`backend/scripts/verify_integrations.py` checks the first three quickly after
keys are added. It also checks Gemini, Cloudflare Workers AI and OpenRouter and
reports WORKING, CONFIGURATION REQUIRED, FAILED or NOT AVAILABLE for each.

## 7. RAILSETU AI limits

- No AI provider key is configured in this repository, so model answers are
  unverified end to end. Without a key the assistant answers from railway data
  and states that the AI is not configured.
- No web-search or news integration exists. The assistant never claims to have
  searched the internet and never invents citations.
- A general railway explanation (RAC, cancellation rules) needs an AI provider.
- Conversation memory is in-process until Redis is added, so a restart clears
  server-side conversations. The browser keeps its own copy.
- Live railway data depends on RailRadar availability. A provider timeout is
  reported as unavailable, never as a position.

## 6. Test coverage gaps

- No automated browser test suite is committed; browser checks were run
  manually through the preview tool and are recorded in
  `docs/TESTING_REPORT.md`.
- Mobile layout was checked at 390 px wide for horizontal overflow on all main
  pages, not on every device size.
- No load or soak test was run.
