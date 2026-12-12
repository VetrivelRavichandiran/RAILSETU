# Repository Audit — RAILSETU Reference Repositories

## Audit Date
2026-12-09

## Reference Repositories Investigated

### Repository 1: RailTrack Live (ananthuKri/train-tracking)

**Stack:** Express 5 + React/Vite + Prisma 7 + PostgreSQL + Redis + BullMQ

**Architecture Highlights:**
- Provider abstraction layer (`ProviderRegistry` → `GuardedProvider` pattern)
- Multi-source data: RailYatri scraper → WhereIsMyTrain scraper → Provider API → Last-verified fallback
- Normalized model (`NormalizedTrainStatus`) shared between API and frontend via Zod schemas
- Cookie-based session auth, scrypt password hashing
- Email reporting with HMAC share links
- BullMQ monitoring worker for scheduled alerts
- Honest data labeling: reported vs estimated positions, DEMO DATA labels

**Valuable Patterns:**
- Provider safety: rate limiting, exponential backoff with jitter, only retry transient failures
- Position estimation: interpolate between stations using actual/expected times, capped at 95% of segment
- Last-verified result fallback (3-day retention)
- No silent fallback to demo data — explicit PROVIDER_NOT_CONFIGURED error
- Formula-neutralized CSV exports (security)
- Redacted logging (no secrets, hashed IPs)

**Limitations:**
- No geospatial database (PostGIS) — uses plain coordinates
- No real-time WebSocket streaming — uses polling
- No ML/prediction engine
- No crowd intelligence or community features
- No Digital Twin simulation

**License:** MIT (permissive reuse)

---

### Repository 2: MapMyTrain (omkarspace/MapMyTrain)

**Stack:** FastAPI + Next.js 16/React 19 + PostGIS 3.4 + Redis + MapLibre GL JS

**Architecture Highlights:**
- PostGIS spatial schema (stations, tracks, trains, telemetry_logs, users)
- Binary WebSocket streaming (16-byte frames: `[TrainID:4][Lng:4][Lat:4][Bearing:2][Delay:2]`)
- LERP interpolation for smooth train movement
- NTES scraper with 62 User-Agent rotation, cookie handshake, 3 fallback endpoints
- Token bucket rate limiter in Redis
- Hourly telemetry cleanup (48h retention)
- MapLibre WebGL canvas with track layers

**Valuable Patterns:**
- Spatial indexes for geospatial queries
- Binary protocol for 97% size reduction vs JSON
- LERP interpolation formula: `P_current = P_start + f × (P_end - P_start)`
- FastAPI + asyncpg connection pool
- Pydantic v2 settings management
- Clean migration files (001-008 SQL)

**Limitations:**
- No authentication (Firebase roadmap item, not implemented)
- No prediction/ML engine
- No crowd intelligence
- No community reports
- NTES scraping may have legal/ToS concerns
- ODbL license — derivative works must share alike

**License:** ODbL 1.0 (open-core, some proprietary features)

---

### Repository 3: TrainRadar (Rajveerbairagi/TrainRadar)

**Stack:** NestJS + Next.js 15 + Prisma + PostgreSQL + Redis + Socket.IO + Leaflet

**Architecture Highlights:**
- Turborepo monorepo with pnpm workspaces
- Redis GEO for spatial queries (GEOADD, GEORADIUS)
- Socket.IO gateway with rooms (train:{id}, viewport)
- Train state machine (UNKNOWN → MOVING → DELAYED → STOPPED → CANCELLED)
- Viewport culling for marker rendering
- TanStack Query + Zustand state management
- CartoDB Dark Matter + OpenRailwayMap tiles
- Design tokens system (radar-primary, alert, success, danger)

**Valuable Patterns:**
- Redis GEO for O(N+log M) nearby queries
- Train state machine with visual states (color-coded markers)
- Socket.IO rooms for targeted updates
- Batch WebSocket updates (train:batch:update)
- Debounced search (300ms)
- Zoom-based clustering
- Space Grotesk / IBM Plex Sans / JetBrains Mono font stack

**Limitations:**
- NestJS complexity for a modular monolith
- IRCTC RapidAPI dependency (paid)
- No PostGIS (uses Redis GEO only)
- No prediction engine
- No crowd/community features
- No Digital Twin

**License:** MIT (permissive reuse)

---

## Cross-Repository Summary

| Capability | RailTrack Live | MapMyTrain | TrainRadar |
|---|---|---|---|
| Real-time tracking | Polling | WebSocket binary | Socket.IO |
| Geospatial DB | No | PostGIS ✓ | Redis GEO |
| Provider abstraction | ✓ Excellent | NTES scraper only | IRCTC only |
| Auth | ✓ Cookie session | No | No |
| Prediction/ML | No | No | No |
| Crowd intelligence | No | No | No |
| Community reports | No | No | No |
| Digital Twin | No | No | No |
| Design system | Basic | Basic | ✓ Tokens |
| Testing | ✓ Comprehensive | ✓ pytest | Limited |

## Reuse Decisions

**Will reuse concepts (not code):**
- RailTrack Live: Provider abstraction pattern, normalized model, honest data labeling, last-verified fallback
- MapMyTrain: PostGIS schema design, LERP interpolation approach, binary WebSocket concept (will use JSON for simplicity in Phase 1-3)
- TrainRadar: Train state machine, design tokens, Socket.IO rooms pattern, viewport culling

**Will develop independently:**
- All RAILSETU-specific features (CrowdSense, Community, Digital Twin, Prediction)
- FastAPI backend (chosen over NestJS for simplicity in modular monolith)
- Next.js frontend with custom design system
- Authentication with JWT + refresh tokens
- PostGIS integration for geospatial

**License compliance:**
- RailTrack Live (MIT) and TrainRadar (MIT) allow reuse
- MapMyTrain (ODbL) — data derivative works must share alike; we will use our own seed data
- All RAILSETU code will be original implementation inspired by patterns, not direct copies
