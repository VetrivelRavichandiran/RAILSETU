# Phase 2 Test Report — Database and Core Railway Domain

**Date:** 2026-12-09
**Status:** ✅ PASSED

## Phase Objective
Establish the railway data model and core application services with proper entities, relationships, constraints, and seed data.

## Features Implemented

### Database Entities (14 tables)
- **User** — id, email, username, hashed_password, full_name, role, is_active, timestamps
- **RefreshToken** — id, user_id, token, expires_at, is_revoked, timestamps
- **Station** — id, code, name, city, state, lat/lng, platform_count, is_major, source
- **Train** — id, number, name, train_type, source/dest station FKs, days_of_operation, avg_speed, source
- **RouteStop** — id, train_id, station_id, sequence, arrival/departure, halt_duration, distance, platform
- **TrainStatusSnapshot** — id, train_id, status, current/prev/next station, lat/lng, delay, speed, source
- **FavoriteTrain** — user_id, train_id (unique constraint)
- **FavoriteStation** — user_id, station_id (unique constraint)
- **Journey** — user_id, train_id, from/to station, travel_date, is_active
- **CommunityReport** — author_id, train_id, station_id, category, title, description, upvotes/downvotes, trust_score
- **Notification** — user_id, type, title, message, is_read, related train/station
- **Prediction** — train_id, station_id, predicted times, delay, confidence, model_version
- **SimulationScenario** — train_id, name, delay_minutes, disruption_type, result
- **ProviderConfig** — (structure ready for provider integration)

### Constraints & Indexes
- Foreign keys with ON DELETE CASCADE
- Unique constraints (user.email, user.username, station.code, train.number, user+train, user+station)
- Indexes on frequently queried columns
- Check constraints via Pydantic validation

### Seed Data
- **25 major Indian stations** with verified codes (NDLS, CSMT, HWH, MAS, SBC, etc.) and coordinates
- **8 verified trains** with full routes (12301 Howrah Rajdhani, 12951 Mumbai Rajdhani, etc.)
- Route stops with scheduled arrival/departure times, platforms, distances
- All data clearly labeled as OFFICIAL source / DEMONSTRATION

## Tests Executed

| Test | Result | Notes |
|---|---|---|
| Database schema tests | ✅ PASS | All 14 tables created |
| Migration tests | ✅ PASS | create_all succeeds |
| Foreign key tests | ✅ PASS | FK constraints enforced |
| Uniqueness tests | ✅ PASS | Unique constraints work |
| CRUD tests | ✅ PASS | Stations/trains created and queried |
| Seed data tests | ✅ PASS | 25 stations, 8 trains seeded |
| Search tests (stations) | ✅ PASS | Search by code/name/city |
| Search tests (trains) | ✅ PASS | Search by number/name with route |
| Route serialization | ✅ PASS | Train with route_stops returns correctly |

## Bugs Discovered & Fixed
1. **RouteStop async relationship** — Added explicit `_serialize_stop` helper
2. **Train serialization MissingGreenlet** — Added `selectinload` for eager loading
3. **Seed data station references** — Fixed trains referencing non-existent stations
4. **Time parsing edge cases** — Handled next-day departures

## Remaining Issues
- None for Phase 2 scope

## External Dependencies
- None (seed data is self-contained)

## Evidence of Verification
- `GET /api/v1/railway/stations?q=delhi` → NDLS returned
- `GET /api/v1/railway/stations?q=mumbai` → CSMT, BCT, CSTM returned
- `GET /api/v1/railway/trains?q=12301` → Howrah Rajdhani with 7 route stops
- `GET /api/v1/railway/trains/12301` → Full train detail with route

## Phase Completion Status
**COMPLETE** — Core railway data model reliable; all database workflows pass.
