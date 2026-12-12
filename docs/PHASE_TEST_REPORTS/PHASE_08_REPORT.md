# RAILSETU — Phase 8 Test Report

**Phase:** 8 — CrowdSense
**Date:** 2026-12-09
**Status:** ✅ Complete

## Phase Objective

Build passenger-demand and crowd-intelligence capabilities with clear data provenance.

## Features Implemented

### CrowdSense Service (`app/services/crowd.py`)
- **CrowdSenseService** — Crowd estimation for trains, stations, routes
- Statistical models based on train type, time of day, station size
- Community report integration
- Clear separation: verified / estimated / community / predicted / simulated
- Crowd forecasts (24-hour)
- Hotspot detection and alerts

### CrowdSense API Endpoints (`app/api/crowd.py`)
- `GET /api/v1/crowd/train/{number}` — Train crowd estimate
- `GET /api/v1/crowd/station/{code}` — Station crowd estimate
- `GET /api/v1/crowd/reports` — Community crowd reports
- `GET /api/v1/crowd/forecast/{type}/{id}` — 24-hour crowd forecast
- `GET /api/v1/crowd/hotspots` — Top crowd hotspots
- `GET /api/v1/crowd/alerts` — Active crowd alerts
- `GET /api/v1/crowd/full` — Complete CrowdSense data

## Files Changed

| File | Description |
|------|-------------|
| `backend/app/services/crowd.py` | CrowdSense service (new) |
| `backend/app/api/crowd.py` | CrowdSense API endpoints (new) |
| `backend/tests/test_phase8_crowd.py` | Phase 8 test suite (new) |

## Tests Executed

### CrowdSense Service Tests
| Test | Status |
|------|--------|
| test_estimate_train_crowd | ✅ PASS |
| test_estimate_train_crowd_not_found | ✅ PASS |
| test_estimate_station_crowd | ✅ PASS |
| test_estimate_station_crowd_not_found | ✅ PASS |
| test_crowd_reports_empty | ✅ PASS |
| test_crowd_forecast | ✅ PASS |
| test_crowd_hotspots | ✅ PASS |
| test_crowd_alerts | ✅ PASS |
| test_full_crowd_sense | ✅ PASS |
| test_score_to_level | ✅ PASS |
| test_crowd_caching | ✅ PASS |

### CrowdSense API Tests
| Test | Status |
|------|--------|
| test_train_crowd | ✅ PASS |
| test_train_crowd_not_found | ✅ PASS |
| test_station_crowd | ✅ PASS |
| test_station_crowd_not_found | ✅ PASS |
| test_crowd_reports | ✅ PASS |
| test_crowd_forecast | ✅ PASS |
| test_crowd_forecast_invalid_type | ✅ PASS |
| test_crowd_hotspots | ✅ PASS |
| test_crowd_alerts | ✅ PASS |
| test_full_crowd_sense | ✅ PASS |
| test_full_crowd_sense_with_train | ✅ PASS |
| test_full_crowd_sense_with_station | ✅ PASS |

## Test Summary

- **Total Tests:** 23
- **Passed:** 23
- **Failed:** 0

## Crowd Estimation Methodology

- **Train level:** Based on train type multiplier + time-of-day peak adjustment + community reports
- **Station level:** Based on station size + train volume + time-of-day + community reports
- **Levels:** low / moderate / high / very_high (0-100 score)
- **Forecast:** 24-hour pattern with peak hours identified
- **Hotspots:** Stations with estimated crowd score > 60

## Data Provenance

Every estimate clearly labels:
- `is_verified` — from official booking data (not available in sandbox)
- `is_estimated` — statistical model (true in sandbox)
- `is_simulated` — hypothetical scenario
- `data_source` — "estimated" with methodology description
- `confidence` — 0.55-0.60 for statistical estimates

## External Dependencies

- **SQLite** — Stores community reports
- **No booking data** — Estimates based on statistical models only

## Evidence of Verification

- Train and station crowd estimates return valid levels
- 24-hour forecasts generated with peak hours
- Hotspots sorted by crowd score
- Data limitations clearly communicated to frontend

## Phase Completion Status

**✅ PHASE 8 COMPLETE**

Exit criteria met:
- CrowdSense generates explainable estimates
- Communicates limitations clearly (not verified occupancy)
- Booking demand not treated as actual occupancy
