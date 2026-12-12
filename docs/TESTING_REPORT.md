# RAILSETU — Testing Report

**Date:** 2026-12-10 (second verification pass)
**Environment:** Windows, Python 3.12 virtualenv, Node 22, SQLite development
database, Chromium preview browser, backend on `127.0.0.1:8000`, frontend on
`127.0.0.1:3000`.

## 1. Summary

| Check | Command | Result |
|---|---|---|
| Backend test suite | `./venv/Scripts/python.exe -m pytest tests -q` | **249 passed, 0 failed** |
| TypeScript | `npx tsc --noEmit` | exit 0, no errors |
| Production build | `npm run build` | Compiled successfully |
| Dev server routes | `curl` on every route | All 200 |
| Live API smoke | 72 HTTP calls across modules | No 5xx after fixes |
| Browser flows | Chromium preview | All exercised, no console error |
| Mobile layout | 390 × 844 viewport | No horizontal overflow on any main page |

The previous baseline was 175 tests. This pass adds 7: 5 startup/index tests and
2 saved-journey delete tests.

## 2. Backend tests

`pytest tests -q` → **249 passed** (65 warnings, all from third-party
`python-jose` and pytest-asyncio deprecations).

New in this pass:

| Test file | Test | Covers |
|---|---|---|
| `test_railway.py` | `test_search_stations_short_code` | 2-letter station code `SC` (was 500) |
| `test_phase13_journeys.py` | `test_journey_history_with_train_route` | history serialises train stops (was 500) |
| `test_phase13_journeys.py` | `test_notifications_with_train` | notification train relation (was 500) |
| `test_phase13_journeys.py` | `test_delete_saved_journey` | new delete endpoint and 404 on repeat |
| `test_phase13_journeys.py` | `test_delete_journey_requires_sign_in` | delete needs a session |
| `test_phase14_integration.py` | `test_operations_full_with_community_report` | UTC freshness (was 500) |
| `test_phase19_startup.py` | 5 tests | production secret/debug guard, hot-path indexes |

The suite runs against `test_railsetu.db` and drops its own tables between
tests, so the development database is not modified.

## 3. Live API smoke test

A 72-call script exercised every module with a real account created in the
development database: register → verify with development code → refresh →
`/users/me` → dashboard → station and train search → train route →
trains-between → all map layers → ETA, delay and punctuality predictions →
crowd train/station/hotspots/alerts/full → operations full → tracking timeline
and snapshots → digital twin simulate and history → assistant status, tools and
chat → community create, list, detail, vote, moderation (403 as expected for a
non-admin) → favorites add/list/remove → journey create, patch → saved journey,
complete, history, notifications, preferences, centre → provider health → PNR
(unconfigured 503) → unauthorised access (403).

Two 5xx responses appeared on the first run (`stations?q=ND` and
`operations/full`). Both were fixed; re-runs returned 200. The remaining
non-2xx answers are intended: 503 for unconfigured PNR, 404 for unavailable live
status, 403 for moderation by a non-admin and for requests without a session.

## 4. Browser verification

Verified in the running app through the Chromium preview tool:

| Flow | Result |
|---|---|
| Home page | Renders, header and footer present, no error |
| Sign in (existing account) | Lands on `/passenger`, session stored |
| Session restore after reload | Stays signed in |
| Sign out | Session cleared, header shows Sign In, home page |
| Protected route while signed out (`/predict`) | Redirects to `/auth` |
| `/predict` while signed in | Stays on the page, ETA list renders with confidence |
| `/crowd` while signed in | Stays, hotspots and alerts render |
| `/journeys` while signed in | Tabs render, journey saved, delete control works |
| Tracking search 12951 | Route timeline, next stop, live status shown as unavailable with notice |
| PNR 1234567890 | "PNR enquiry is not configured" message, no fake data |
| Assistant chat | Clear configuration notice, no fake answer |
| Community create report | Report appears in the list |
| Community vote | Report marked Confirmed |
| `/admin` as passenger | Access notice, no data shown |
| `/admin` as admin | Not verified in this pass: no admin account exists in the dev database |
| Map | 25 stations, routes, zoom, filters, labels without overlap |
| Console and network | No JavaScript error, no failed request on any route |

## 5. Mobile layout

Viewport fixed at 390 × 844. Horizontal overflow measured with
`document.documentElement.scrollWidth > innerWidth` after navigating to `/`,
`/map`, `/tracking`, `/passenger`, `/journeys`, `/community`, `/twin`,
`/predict`, `/crowd`, `/pnr`, `/assistant`. Result: no overflow on any page.
The header menu button opens the mobile menu, and its links navigate.

## 6. Not verified (no credentials)

| Service | Why |
|---|---|
| RailRadar live position, schedule, PNR | No `RAILRADAR_API_KEY` |
| OpenAI assistant answers and tool calls | No `OPENAI_API_KEY` |
| SMTP delivery | No `SMTP_*` settings |
| PostgreSQL runtime | Only SQLite was exercised |
| Admin page with a real admin account | The development database has no admin user |

These are implementation-complete and covered by contract or unit tests, but a
successful local test is not proof of a live integration. See
`docs/API_INTEGRATIONS.md` and `docs/KNOWN_LIMITATIONS.md`.

## 7. How to repeat

```bash
cd backend
./venv/Scripts/python.exe -m pytest tests -q -p no:logging

cd ../frontend
npx tsc --noEmit
npm run build
npm run dev
```

For the live integration check after adding keys:

```bash
cd backend
./venv/Scripts/python.exe scripts/verify_integrations.py
```

## Phase 20 — Assistant, Digital Twin 3D, .env (2026-12-10)

- New tests: `backend/tests/test_phase20_assistant.py` (6 tests) — unconfigured notice, empty message 422, long message 422, conversation cap 20, unknown train, running-status tool.
- Full suite: **188 passed** (was 182). No failures.
- Backend restart with new `.env`: `GET /api/v1/health` = 200. Assistant without key returns notice, empty message = 422.
- Frontend: `npx tsc --noEmit` = 0. Browser check on `/twin`: simulation ran, `.scene-3d` scene present, "3D delay profile" panel present with `+30m` at NDLS. A full-page screenshot timed out, so the corridor was not viewed as a picture.
- Live paths still not tested: RailRadar, OpenAI, SMTP (no credentials).

## Phase 22 — Dataset knowledge layer (2026-12-12)

- Final full suite: **227 passed, 0 failed** in 162 s. 16 new tests in
  `backend/tests/test_phase22_knowledge.py`; no existing test was changed.
- One earlier full run overlapped another test process that used the same
  `test_railsetu.db`; it produced 2 fixture errors. Both tests and all knowledge
  tests passed when re-run alone, and the two clean full runs passed 225/225 and
  227/227.
- Dataset compile: 6649 lines → 3296 records in 6.4 s; warm load from the
  compiled cache 303 ms.
- Offline evaluation (`scripts/evaluate_knowledge.py`, seed 7): intent 0.571
  (nearest example) vs 0.343 (rules) on 35 held-out examples; glossary top-1
  0.73 on 200 terms; rules recall@3 0.84; safety recall@3 1.00; complaint
  accuracy 0.518 over 10 families on 56 held-out records; 0 unsafe or off-topic
  records in the corpus.
- Retrieval latency: median 2.06 ms, p95 2.71 ms per full enrichment bundle
  (rules + safety + glossary + complaint + intent).
- Live server check on `127.0.0.1:8011`: `/api/v1/health` 200,
  `/api/v1/knowledge/status` available with 3296 records, glossary lookup for
  RAC returned a labelled definition, complaint classification returned
  `cleanliness` / Housekeeping with `submitted: false`, and
  `/api/v1/assistant/chat` ("What is RAC?") answered through the configured
  Gemini key, grounded by the glossary block (1659 ms provider latency).
- Found during that check: the HTTP client logged the Gemini URL with the API
  key in the query string. `setup_logging()` now keeps `httpx` and `httpcore`
  at WARNING so no key can reach a log. This was a pre-existing defect.
- Not tested: real passenger traffic, a dataset replaced while the server runs,
  and an answer built from reference notes when the model is available for a
  policy question (only the glossary path was observed live).
- Detail: `docs/KNOWLEDGE_LAYER.md`.

## Phase 23 — Independent validation (2026-12-12)

This pass read the code, not the earlier report, and found seven defects. Each
fix is small and has a regression test.

- Full suite after the fixes: **239 passed, 0 failed** (28 tests in
  `tests/test_phase22_knowledge.py`). No test was weakened or removed.
- Frontend: `npx tsc --noEmit` exit 0; `npm run build` exit 0. The first build
  failed on a transient Google font download and passed on retry.
- Data: 6649 lines → 2086 accepted (775 rules, 615 terms, 233 safety, 276
  complaints, 175 intent, 12 hallucination), 2213 rejected. Compile 5.5 s,
  cache 677 KB, warm load 303–370 ms, Python memory 27.2 MB.
- Defects fixed: checklist text in the rules corpus (85 records, 75 duplicates
  of one line); 186 duplicate questions and 716 duplicate term+language rows;
  vague queries relabelled `railway_rules` at 0.9 confidence; policy words
  ignored when the intent was `train_info`; 182 shown as a current helpline;
  romanized Hindi forced to English; glossary terms from the wrong script;
  fuzzy glossary terms such as "Porter" for a bicycle question; cache not
  invalidated by compiler changes.
- Offline evaluation: intent 0.571 vs majority 0.429 and rules 0.371 on 35
  held-out examples (2 near duplicates); glossary 0.755 on 200 terms; rules and
  safety recall@3 1.00 (index check); complaint 0.518 vs majority 0.214 on 56
  records over 10 classes; 0 unsafe/off-topic records.
- Startup: layer enabled, `KNOWLEDGE_ENABLED=false`, and a missing dataset
  folder all returned `GET /api/v1/health` 200. Disabled and missing states
  report a short reason in `/knowledge/status`; chat falls back to the existing
  notice.
- Concurrency: 20 parallel searches 26 ms (all 200), 10 parallel chats with no
  AI key 268 ms (all 200), status median 1.5 ms.
- Live chat (Gemini, RailRadar): Hindi, Tamil and Telugu answers in the same
  script, live train status labelled `THIRD_PARTY`; Hinglish detected as
  `code-mixed`; seat availability refused honestly; emergency answer gave 139,
  112, 108. Six calls wrote zero `key=` lines to the log.
- Live Tamil answer showed one Telugu word before the term-script filter was
  added. After the fix, a unit test confirms the filter, but the Tamil live
  answer was not re-run.
- Not tested: real passenger traffic, a production dataset swap, SMS/email, and
  the AI answer for a policy question from reference notes (only glossary and
  safety paths were observed live).

## Phase 24 — Final stabilization pass (2026-12-12)

- Checkpoint before changes: git commit `dab2f8b` (the project had no repository).
  `.env`, databases, `venv/`, `node_modules/` are ignored; the seven datasets are
  tracked. Roll back with `git reset --hard dab2f8b`.
- Fixed the verified Tamil ticket-status misroute. "என் டிக்கெட் நிலை என்ன?" was
  `live_status` because the generic word நிலை (status) matched first. A
  ticket-status phrase now maps to `pnr` in Tamil, Kannada, Telugu, Hindi and
  English. Live check: the assistant answered in Tamil and asked for the
  10-digit PNR.
- Added follow-up entity reuse. "Where is train 12627 now?" then "Is it late?"
  now reuses 12627 from the same conversation and fetches fresh live status.
  Live check: second answer used a new RailRadar reading (42 minutes late) and
  the source. A new conversation and an unrelated question do not reuse it;
  tests cover both.
- Added a deterministic clarification for a PNR or live-status question with no
  number. It asks for the exact value instead of a generic failure when no AI
  provider is available.
- Added `BACKEND_URL` to the Next.js proxy. The default is unchanged
  (`http://localhost:8000`), so local development still works. README now states
  that the browser always calls `/api/v1` and no backend URL or key is bundled.
- Tested and rejected a BM25 rerank (question-word bonus). It did not change the
  top note on the failing policy queries, so it was reverted to keep retrieval
  simple. Policy-note relevance remains a known BM25 limitation.
- Live PNR provider call with a random 10-digit number returned "PNR not found"
  and the assistant said so. No result was invented. This proves the provider
  path is connected; it does not prove a real ticket's data.
- Full suite: **249 passed, 0 failed** (255 s; 10 new stability tests).
  TypeScript exit 0; production build exit 0.
- Latest performance (same machine, after the test run): cache load 362 ms,
  Python memory 27.2 MB, chat with knowledge 6.7 ms median vs 1.6 ms disabled,
  retrieval bundle 3.6 ms median, 20 parallel searches 46 ms.
- Still absent: seat availability, fare enquiry, platform feed for every train,
  and complaint submission to an official railway system. These need a real
  provider and are documented as unavailable rather than simulated.
