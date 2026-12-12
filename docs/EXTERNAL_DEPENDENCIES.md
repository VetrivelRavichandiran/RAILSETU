# RAILSETU — External Dependencies

**Last Updated:** 2026-12-09

## Required External Services

### 1. RailRadar API (Primary Railway Data Provider)
- **URL:** https://api.railradar.in
- **Docs:** https://railradar.in/docs
- **Purpose:** Live train positions, schedules, train/station search, PNR
- **Auth:** `Authorization: Bearer <key>` (`RAILRADAR_API_KEY`)
- **Status:** Adapter implemented against the `/v1` contract; awaiting credentials
- **Fallback:** Stored timetable data and an honest "unavailable" state
- **Rate Limits:** plan-based; the adapter tracks `X-RateLimit-*` headers

### 2. OpenAI API (AI Assistant — Phase 12)
- **URL:** https://api.openai.com
- **Purpose:** Natural language railway assistant with tool calling
- **Auth:** API key (`OPENAI_API_KEY`); model from `OPENAI_MODEL`
- **Status:** Implemented; live call needs credentials
- **Fallback:** Clear notice; the rest of the app keeps working

See `docs/API_INTEGRATIONS.md` for endpoints and error mapping.

### 3. Map Tiles (Geospatial — Phase 6)
- **Options:** OpenStreetMap (free), Mapbox (paid), CartoDB
- **Purpose:** Base map for railway map visualization
- **Status:** Leaflet with OSM tiles planned
- **License:** OSM requires attribution

## Optional External Services

### Redis (Caching & Real-time)
- **Purpose:** Cache, WebSocket pub/sub, rate limiting
- **Status:** In-memory fallback for dev
- **Production:** Redis recommended for scale

### SMTP (Email Notifications — Phase 13)
- **Purpose:** Email alerts, reports
- **Status:** Not yet implemented
- **Options:** SendGrid, Mailgun, SES, Gmail

## Internal Dependencies

### Python Packages
- fastapi, sqlalchemy, pydantic, jose, passlib, httpx, pytest

### Node Packages
- next, react, tailwindcss, lucide-react, framer-motion, recharts

## Dependency Versions

See `backend/requirements.txt` and `frontend/package.json` for exact versions.
