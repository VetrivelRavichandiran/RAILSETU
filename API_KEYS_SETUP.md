# RAILSETU — API Key Setup

RAILSETU has two optional external integrations. Both run fully on the server;
no key is ever sent to the browser.

| Service | Enables | Required variables |
|---|---|---|
| SMTP server | Real account verification email | `SMTP_HOST`, `SMTP_FROM`, `SMTP_USER`, `SMTP_PASSWORD` |
| RailRadar | Live train status, schedules, train/station search, PNR | `RAILRADAR_API_KEY` |
| Gemini | Primary AI provider | `GEMINI_API_KEY`, `GEMINI_MODEL` |
| Cloudflare Workers AI | Secondary AI provider | `CLOUDFLARE_API_TOKEN`, `CLOUDFLARE_ACCOUNT_ID`, `CLOUDFLARE_MODEL` |
| OpenRouter | Third AI provider | `OPENROUTER_API_KEY`, `OPENROUTER_MODEL` |
| OpenAI (legacy) | Used only after the three above | `OPENAI_API_KEY`, `OPENAI_MODEL` |

Without the keys the app still runs: it serves stored timetable data, labels
live status as unavailable, and returns a clear message for PNR and AI chat.
It never invents live data or passenger data.

## 1. Where to put the keys

All keys go in **`backend/.env`**. This file is ignored by `.gitignore`.
`backend/env.example` is the template with placeholders only.

```env
RAILRADAR_API_KEY=
RAILRADAR_BASE_URL=https://api.railradar.in

OPENAI_API_KEY=
OPENAI_MODEL=gpt-4o-mini

# PNR provider. irctc.dev gives 10,000 free calls.
# Key: https://irctc.dev/dashboard  (sign in with Google, no card)
# RailCore PNR needs its paid Starter plan.
PNR_API_URL=https://api.irctc.dev/api/v1/pnr/{pnr}
PNR_API_KEY=
```

Never put these values in `frontend/.env*` or in any `NEXT_PUBLIC_*` variable:
anything with that prefix is visible in the browser.

## 2. SMTP for verification email

Every new account must confirm its email with a 6 digit code. The code is sent
over SMTP, using the Python standard library, so no extra package is needed.

Add to `backend/.env`:

```env
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USER=you@gmail.com
SMTP_PASSWORD=your-app-password
SMTP_FROM=you@gmail.com
SMTP_STARTTLS=true
SMTP_SSL=false
```

Gmail: turn on 2-Step Verification, then create an **App Password** at
<https://myaccount.google.com/apppasswords> and use it as `SMTP_PASSWORD`.

Other providers:

| Provider | Host | Port | SSL |
|---|---|---|---|
| Resend | `smtp.resend.com` | 465 | `SMTP_SSL=true`, user `resend`, password = API key |
| Brevo | `smtp-relay.brevo.com` | 587 | STARTTLS |
| Mailgun | `smtp.mailgun.org` | 587 | STARTTLS |
| Amazon SES | `email-smtp.<region>.amazonaws.com` | 587 | STARTTLS |

Rules enforced by the backend:

- Code lifetime: `VERIFICATION_CODE_TTL_MINUTES` (default 10).
- Wrong attempts: `VERIFICATION_MAX_ATTEMPTS` (default 5), then a new code is needed.
- Resend cooldown: `VERIFICATION_RESEND_SECONDS` (default 60).
- Only a keyed hash of the code is stored, never the code itself.
- Without SMTP, the code is shown in development. Production returns 503 on
  registration, so no unverified account is created silently.
- `REQUIRE_EMAIL_VERIFICATION=false` turns the check off for a private
  deployment.

## 3. RailRadar

- Sign up at <https://railradar.in/> and create an API key in the dashboard.
- Docs: <https://railradar.in/docs>
- Auth: `Authorization: Bearer <key>` (or `X-Api-Key`).
- Base URL: `https://api.railradar.in`

Endpoints the adapter uses:

| Feature | Endpoint |
|---|---|
| Train autocomplete | `GET /v1/lookup/search/trains?q=` |
| Station autocomplete | `GET /v1/lookup/search/stations?q=&limit=` |
| Schedule and route | `GET /v1/trains/{number}?haltsOnly=true` |
| Live running status | `GET /v1/trains/{number}/live?includeCoordinates=true` |
| PNR status | `GET /v1/pnr/{pnr}` |

All responses use the envelope `{ "success": true, "data": ..., "meta": ... }`.
The adapter reads `data` and maps errors: 401/403 → auth error, 404 → not found,
429 → rate limit, 5xx → provider error.

**Live honesty:** RailRadar sets `isLive: false` when a position is estimated
rather than observed. RAILSETU then reports `data_status: "unavailable"` with an
"estimated position" notice. It does not label an estimate as live.

**Limits:** RailRadar applies plan-based rate limits. The adapter tracks
`X-RateLimit-*` headers and raises a rate-limit error when the budget is gone.
See <https://railradar.in/docs/rate-limits> for the current plan limits.

## 4. OpenAI

- Create a key at <https://platform.openai.com/api-keys>.
- `OPENAI_MODEL` must be a model ID your account can use. Valid examples:
  `gpt-4o-mini` (default), `gpt-4.1-mini`, `gpt-4o`.
- The assistant calls the models endpoint-verified model name from this setting
  and uses tool calling against RAILSETU data services.
- Errors are returned as a short message; the key is never logged.

## 4b. RAILSETU AI providers

Set at least one provider. The assistant tries them in `AI_PROVIDER_ORDER`
(default `gemini,cloudflare,openrouter`) and falls back on timeout, rate limit
or outage. A request may name one provider for debugging; it then never falls
back.

```env
# 1. Google Gemini — https://aistudio.google.com/apikey (free tier)
GEMINI_API_KEY=
GEMINI_MODEL=gemini-3.5-flash-lite

# 2. Cloudflare Workers AI — account id from the dashboard
#    The token needs the Workers AI permission.
CLOUDFLARE_API_TOKEN=
CLOUDFLARE_ACCOUNT_ID=
CLOUDFLARE_MODEL=@cf/meta/llama-3.3-70b-instruct-fp8-fast

# 3. OpenRouter — https://openrouter.ai/keys (free-tier model by default)
OPENROUTER_API_KEY=
OPENROUTER_MODEL=nvidia/nemotron-3-ultra-550b-a55b:free
```

All three are free-tier compatible. Respect each provider's quota and terms.
No key is ever sent to the browser. `GET /api/v1/assistant/config` returns only
booleans and model names.

Without any key the assistant still answers railway questions from RAILSETU
data and states that the AI model is not configured. It never invents live data.
There is also no web-search integration, so it never claims to have searched the
internet.

## 5. Verify the keys

From the backend folder:

```bash
./venv/Scripts/python.exe scripts/verify_integrations.py
```

The script prints the configured model and base URL, masks the keys, calls
RailRadar (health, station search, live status for train 12951) and a one-token
OpenAI chat request. Exit codes: `0` all configured checks pass, `1` a check
failed, `2` no key is configured. Restart the backend after you change `.env`.

You can also check the API:

```bash
curl http://127.0.0.1:8000/api/v1/provider/health
curl http://127.0.0.1:8000/api/v1/assistant/status
curl http://127.0.0.1:8000/api/v1/pnr/1234567890
curl http://127.0.0.1:8000/api/v1/tracking/12951
```

Expected without keys: provider health shows `railradar` as `configured: false`,
assistant status shows `configured: false`, PNR answers `503`, tracking answers
`data_status: "unavailable"`.

## 6. Status by configuration

| Feature | No keys | RailRadar only | OpenAI only | Both |
|---|---|---|---|---|
| Auth, favourites, community | ✅ | ✅ | ✅ | ✅ |
| Timetable search and routes | ✅ | ✅ | ✅ | ✅ |
| Live running status | ❌ unavailable | ✅ | ❌ unavailable | ✅ |
| PNR status | ❌ 503 | ✅ | ❌ 503 | ✅ |
| AI assistant | ❌ notice | ❌ notice | ✅ | ✅ |
| Delay prediction, crowd, digital twin | ✅ (model/community data) | ✅ | ✅ | ✅ |

## 7. Security notes

1. `.env` is git-ignored. Do not commit it or paste keys into issues or docs.
2. Rotate a key immediately if it is exposed.
3. Use HTTPS in production; keys travel in request headers to the provider.
4. Set a strong `JWT_SECRET_KEY`; the repository default is for development only.
5. PNR responses are personal data. The backend does not store them.

---

**RAILSETU — Connecting Journeys. Predicting Tomorrow.**
