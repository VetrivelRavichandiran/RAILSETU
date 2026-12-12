# RAILSETU AI — Intelligent Railway Companion

RAILSETU AI answers railway questions in English, Hindi, Tamil, Kannada and
Telugu. Railway facts come from RAILSETU data services, never from model memory.
Every answer states its source, provider and data freshness.

## 1. Architecture

```
frontend/src/components/AssistantPage.tsx   chat UI, streaming, history
frontend/src/components/Markdown.tsx        safe Markdown renderer
frontend/src/components/FloatingAssistant   entry point on every page
                │  POST /api/v1/assistant/chat/stream (SSE)
                ▼
backend/app/api/assistant.py                routes, validation, auth-optional
backend/app/services/assistant.py           intent → prefetch → model → answer
backend/app/services/ai/intent.py           offline intent + language detection
backend/app/services/ai/conversation.py     bounded memory + summarisation
backend/app/services/ai/orchestrator.py     routing, fallback, metrics
backend/app/services/ai/providers.py        Gemini, Cloudflare, OpenRouter
backend/app/services/ai/types.py            normalized request/response types
backend/app/services/pnr_service.py         shared PNR provider logic
```

Flow for each message:

1. Detect the intent, language, train number, PNR, origin and destination.
2. Prefetch the railway data the question needs (train, route, live status, PNR,
   station, journey). This data is put in a system message labelled
   "Verified railway data".
3. Ask the AI provider to answer, with 14 railway tools available for follow-up
   questions.
4. If all providers fail, answer from the prefetched data, or say honestly that
   the information is unavailable.

## 2. Providers

| Order | Provider | Variables | Notes |
|---|---|---|---|
| 1 | Google Gemini | `GEMINI_API_KEY`, `GEMINI_MODEL` | primary |
| 2 | Cloudflare Workers AI | `CLOUDFLARE_API_TOKEN`, `CLOUDFLARE_ACCOUNT_ID`, `CLOUDFLARE_MODEL` | OpenAI-compatible endpoint |
| 3 | OpenRouter | `OPENROUTER_API_KEY`, `OPENROUTER_MODEL` | free-tier model by default |
| 4 | OpenAI (legacy, optional) | `OPENAI_API_KEY`, `OPENAI_MODEL` | only after the three above |

Behaviour:

- A request goes to one provider, not all of them.
- If the first provider sends no token for `AI_HEDGE_DELAY_SECONDS` (default 4),
  the next provider starts in parallel and the first token wins. The slower
  request is cancelled. Set the value to 0 to try providers one at a time.
- A timeout, rate limit or outage moves the request to the next provider.
- All provider HTTP calls share one pooled connection, so DNS and TLS setup are
  not repeated for every message.
- `provider` in the chat request pins one provider for debugging. It never
  falls back.
- Three consecutive failures open a 60 second circuit breaker for that provider.
- An authentication failure opens the circuit at once.
- Responses are normalized to `AIResponse` (text, tool calls, usage, latency).
- Timeouts, optional retries, per-provider latency and request counters, and
  error classes are all recorded. No key or raw provider error body is logged
  or returned. `AI_MAX_RETRIES` defaults to 0 so a failure falls over to the
  next provider instead of waiting on the same one twice.
- When the answer already has verified railway data in the prompt, the tool
  round is skipped and the answer streams at once. This removes one model round
  trip per data question.

## 3. Railway tools

`search_trains`, `search_stations`, `get_train_details`, `get_train_route`,
`get_train_running_status`, `check_pnr_status`, `get_station_details`,
`get_train_eta`, `get_delay_prediction`, `get_crowd_estimation`,
`get_community_reports`, `compare_trains`, `get_journey_information`,
`simulate_train_delay`, `web_search`. The last one uses Tavily and returns
titles, links and page text. The model must cite those links.

The live status tool uses the configured railway provider. Without one it
returns `data_status: "unavailable"` and the assistant says so. A stored
snapshot older than one hour is reported as `stale_snapshot`, never as live.

## 4. Endpoints

| Method | Path | Auth | Purpose |
|---|---|---|---|
| GET | `/api/v1/assistant/status` | — | provider state, tools, languages |
| GET | `/api/v1/assistant/config` | — | boolean config state, model names |
| GET | `/api/v1/assistant/providers` | — | circuits, counters, latency |
| GET | `/api/v1/assistant/providers/health` | admin when signed in | one-token live check |
| POST | `/api/v1/assistant/chat` | optional | one chat turn |
| POST | `/api/v1/assistant/chat/stream` | optional | SSE: meta, status, delta, done |
| GET | `/api/v1/assistant/conversations` | optional | own conversation list |
| POST | `/api/v1/assistant/conversations` | optional | start a conversation |
| GET | `/api/v1/assistant/conversations/{id}` | optional | history |
| POST | `/api/v1/assistant/conversations/{id}/clear` | optional | clear messages |
| DELETE | `/api/v1/assistant/conversations/{id}` | optional | delete |
| GET | `/api/v1/assistant/tools` | — | tool catalogue |

A conversation that belongs to a signed-in user is not readable by another user.

## 5. Frontend

- Floating RAILSETU AI entry point on every page.
- Full assistant page: welcome screen, six quick actions, conversation history,
  new chat, clear chat, copy, regenerate, stop, language selector.
- Streaming answers with a typing indicator and a stop control.
- Markdown: headings, lists, tables, code blocks, links.
- Sources, provider, model and timestamp on each answer.
- Local conversation history in `localStorage`; server history for signed-in
  users is tagged with the user id.

## 6. Honest limits

- No AI key is configured in this repository, so AI answers are not verified
  end to end. The UI says so.
- Web search works when `TAVILY_API_KEY` is set. The assistant cites the real
  links it receives and never invents citations.
- Railway live data depends on `RAILRADAR_API_KEY`. PNR needs a PNR provider.
- Delay predictions are statistical estimates, not live data.
- Conversation memory is process-local until Redis is added.

## 7. Verify

```bash
cd backend
./venv/Scripts/python.exe scripts/verify_integrations.py
```

Each integration reports WORKING, CONFIGURATION REQUIRED, FAILED or NOT
AVAILABLE. Mocked pytest cases prove routing and fallback only.
