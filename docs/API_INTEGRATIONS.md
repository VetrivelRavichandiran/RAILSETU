# RAILSETU — API Integrations

**Last Updated:** 2026-12-10 (second verification pass)

This document states which integrations are fully operational, which need
credentials, and which are not available. It is the source of truth for the
data-provenance labels in the UI.

> This file was renamed from `docs/API_INTEGRATION.md`. The content is the same
document, kept as the single source of truth.

## 1. Summary

| Integration | Class | Needs | Verified in this repository |
|---|---|---|---|
| RailRadar live running status | Operational with user-provided credentials | `RAILRADAR_API_KEY` | Contract tests and a real live response on 2026-12-11 (train 12627, `data_status: live`) |
| RailRadar schedule and route | Operational with credentials | `RAILRADAR_API_KEY` | Contract tests |
| RailRadar train/station search | Operational with credentials | `RAILRADAR_API_KEY` | Contract tests |
| RailRadar PNR | Operational with credentials | `RAILRADAR_API_KEY` or custom PNR provider | Contract tests; 503 path tested |
| Gemini assistant (primary) | Operational with user-provided credentials | `GEMINI_API_KEY`, `GEMINI_MODEL` | Adapter, normalization, fallback and error classes unit tested; live call not run (no key) |
| Cloudflare Workers AI (secondary) | Operational with user-provided credentials | `CLOUDFLARE_API_TOKEN`, `CLOUDFLARE_ACCOUNT_ID`, `CLOUDFLARE_MODEL` | Same tests; live call not run (no key) |
| OpenRouter (third) | Operational with user-provided credentials | `OPENROUTER_API_KEY`, `OPENROUTER_MODEL` | Same tests; live call not run (no key) |
| OpenAI assistant (legacy) | Optional, used only after the three above | `OPENAI_API_KEY`, `OPENAI_MODEL` | Tool-call request shape unit tested; live call not run (no key) |
| Local timetable and station data | Fully operational | none | 163 backend tests |
| Delay prediction | Fully operational (statistical baseline on stored data) | none | Backend tests |
| Crowd estimates and community reports | Fully operational (labelled estimates/user reports) | none | Backend tests |
| Digital twin simulation | Fully operational (labelled simulation) | none | Backend tests |
| Account verification email | Operational with user-provided credentials | SMTP settings in the backend .env | Development console path tested end to end; real mail not sent (no SMTP account) |
| OpenStreetMap tiles | Operational | none; attribution required | Rendered by the map page |
| Seat availability, fare, coach position | Not integrated | a licensed source | Not shown as real data |

## 2. RailRadar

- Base URL: `https://api.railradar.in`
- Auth header: `Authorization: Bearer <key>` (also accepts `X-Api-Key`)
- Envelope: `{ "success": bool, "data": ..., "meta": {...} }`
- Database of record for schedules; live positions are anonymised GPS reports
  shared by RailRadar users, validated against the mapped route.
- RailRadar is independent and not affiliated with Indian Railways, CRIS or
  IRCTC. It states that PNR data is aggregated from external sources and is not
  authoritative.

Endpoints used:

| Method | Path | Used for |
|---|---|---|
| GET | `/v1/lookup/search/trains?q=` | Train autocomplete |
| GET | `/v1/lookup/search/stations?q=&limit=` | Station autocomplete and key health check |
| GET | `/v1/trains/{number}?haltsOnly=true` | Schedule, route, platform, distance |
| GET | `/v1/trains/{number}/live?includeCoordinates=true` | Position, delay, next halt, ETA |
| GET | `/v1/pnr/{pnr}` | PNR status and passenger berths |

Error mapping in `app/services/providers.py` and `app/api/pnr.py`:

| Provider response | RAILSETU behaviour |
|---|---|
| 401 / 403 | Auth error; PNR answers 502, tracking falls back to unavailable |
| 404 | Not found (`None` / 404) |
| 429 | Rate-limit error; no retry storm |
| 5xx, timeout | Provider error / timeout after retries; honest unavailable state |
| `isLive: false` | `data_status: "unavailable"` with an estimated-position notice |

Caching: train details and routes 600 s, search 300 s, live status 30 s.
Retries: up to 3 with exponential backoff for transient errors only.

## 3. SMTP (account verification)

- Delivery uses the Python standard library `smtplib` in a worker thread, so no
  extra dependency is needed.
- Settings: `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM`,
  `SMTP_FROM_NAME`, `SMTP_STARTTLS`, `SMTP_SSL`, `SMTP_TIMEOUT_SECONDS`.
- Codes: 6 digits, 10 minute lifetime, 5 attempts, 60 second resend cooldown.
  A keyed HMAC-SHA256 hash is stored; the plain code is not.
- Outside production the API returns the code as `dev_code` and the page shows
  it in a banner at the top (demo display for Rack It Up 2026). Set
  `SHOW_VERIFICATION_CODE=false` to hide it. In production the value is always
  hidden, and registration answers 503 without SMTP.
- A failed send keeps the account and offers resend; it never marks the email
  verified.

## 4. OpenAI

- Model from `OPENAI_MODEL`; no model is hardcoded in the request.
- The assistant uses function calling with twelve backend tools. Tool results
  include a `source` field so the model can cite them.
- The assistant message keeps its `tool_calls` block in the follow-up request;
  without it the API rejects the tool result.
- Failures return a short message with the error type only. The key is never
  logged or returned.
- Without a key the `/assistant/chat` response says the assistant is not
  configured and points to the pages that work.

## 5. Custom PNR provider

If `PNR_API_URL` and `PNR_API_KEY` are set, they take priority over RailRadar
for PNR. The URL must contain `{pnr}`; the key is sent as a Bearer token.
Responses may be a raw JSON object or a `{success, data}` envelope.

## 6. Data honesty rules

1. An external position is labelled live only when the provider reports
   `isLive: true`.
2. Timetable times are marked `time_source: "timetable"`.
3. Predictions and simulations are labelled as such.
4. No provider result is fabricated. Missing data produces an empty or
   unavailable state with a notice.
5. Keys live only in the backend environment; the browser never receives them.

## 7. How to verify

```bash
cd backend
./venv/Scripts/python.exe scripts/verify_integrations.py
```

See `API_KEYS_SETUP.md` for key acquisition and expected responses.
