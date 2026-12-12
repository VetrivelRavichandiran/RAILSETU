# RAILSETU — Decisions Log

**Last Updated:** 2026-12-09

## Decision 001: Backend Framework
- **Date:** 2026-12-09
- **Decision:** FastAPI (Python)
- **Alternatives Considered:** NestJS (TrainRadar), Express (RailTrack Live)
- **Rationale:** Python enables ML/prediction engine without language switch; async support; simpler than NestJS for modular monolith
- **Impact:** Backend written in Python; all API routes in FastAPI

## Decision 002: Frontend Framework
- **Date:** 2026-12-09
- **Decision:** Next.js 15 (App Router) + TypeScript
- **Alternatives Considered:** React + Vite (RailTrack Live)
- **Rationale:** SSR for SEO; App Router; built-in routing; matches reference repos
- **Impact:** All UI in Next.js; server + client components

## Decision 003: Database
- **Date:** 2026-12-09
- **Decision:** PostgreSQL + PostGIS (production), SQLite (dev default)
- **Alternatives Considered:** MongoDB, MySQL
- **Rationale:** PostGIS for spatial queries (MapMyTrain pattern); SQLAlchemy supports both dialects
- **Impact:** Schema designed for PostGIS; SQLite fallback for sandbox

## Decision 004: Authentication
- **Date:** 2026-12-09
- **Decision:** JWT (access + refresh tokens)
- **Alternatives Considered:** Cookie sessions (RailTrack Live), Firebase (MapMyTrain roadmap)
- **Rationale:** Stateless; works across API/frontend; simpler than session stores
- **Impact:** bcrypt password hashing; token rotation; refresh token blacklist

## Decision 005: Real-time Transport
- **Date:** 2026-12-09
- **Decision:** Native FastAPI WebSockets (JSON frames)
- **Alternatives Considered:** Socket.IO (TrainRadar), binary protocol (MapMyTrain)
- **Rationale:** Simpler; no extra dependency; sufficient for tracking frequencies
- **Impact:** WebSocket endpoint at `/api/v1/stream`; JSON frames

## Decision 006: Mapping Library
- **Date:** 2026-12-09
- **Decision:** Leaflet (initial), MapLibre GL JS (production target)
- **Alternatives Considered:** MapLibre only, Google Maps
- **Rationale:** Leaflet simpler for dev; MapLibre for performance at scale
- **Impact:** Map component designed for both; Leaflet first

## Decision 007: Railway Data Provider
- **Date:** 2026-12-09
- **Decision:** RailRadar API (primary), Mock provider (fallback)
- **Alternatives Considered:** NTES scraper (MapMyTrain), IRCTC RapidAPI (TrainRadar)
- **Rationale:** RailRadar documented API; legal/safe; mock for testing
- **Impact:** Provider abstraction layer; RailRadar adapter ready

## Decision 008: Testing Framework
- **Date:** 2026-12-09
- **Decision:** pytest (backend), Vitest (frontend), Playwright (E2E)
- **Alternatives Considered:** Jest, Mocha
- **Rationale:** pytest standard for Python; Vitest fast for TS; Playwright for E2E
- **Impact:** Test suite in `backend/tests/` and `frontend/`

## Decision 009: Design System
- **Date:** 2026-12-09
- **Decision:** Custom RAILSETU tokens (midnight navy, cyan, violet)
- **Alternatives Considered:** TrainRadar radar palette, shadcn/ui defaults
- **Rationale:** Original branding; inspired by TrainRadar tokens
- **Impact:** Tailwind config with custom colors, fonts, shadows

## Decision 10: Data Provenance
- **Date:** 2026-12-09
- **Decision:** Unified DataSource enum (official, third_party, community, ai_predicted, estimated, simulated, unavailable)
- **Alternatives Considered:** Ad-hoc labels
- **Rationale:** Transparent intelligence principle; visible in UI
- **Impact:** Every data record has source field; UI displays provenance
