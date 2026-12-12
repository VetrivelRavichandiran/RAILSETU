# RAILSETU — Test Data Cleanup Report

**Database inspected:** `backend/railsetu.db` (development database, read-only inspection)
**Date:** 2026-12-10
**Deletion status:** NOTHING WAS DELETED. This report is for review.

## 1. Test accounts

| User id | Email | Username | Role |
|---|---|---|---|
| 3 | smoke_1796933407@example.com | smoke1796933407 | PASSENGER |
| 4 | smoke2_1796933626@example.com | smoke21796933626 | PASSENGER |

No other account has a `smoke*` name.

## 2. Community reports

| Report id | Author | Title | Created |
|---|---|---|---|
| 1 | user 4 (smoke2) | Smoke live report | 2026-12-10 20:13:48 |
| 2 | user 2 (resetui, real UI test) | UI smoke check on platform | 2026-12-10 20:33:23 |

Report 1 has one vote: `community_report_votes.id=1`, user 2, type `confirm`.
Report 1 is marked confirmed. Expiry for both: 2026-12-17.

## 3. Journeys created by tests

| Journey id | User | Train | From → To | Active |
|---|---|---|---|---|
| 2 | 3 | 2 (12951) | — | yes |
| 3 | 3 | 2 (12951) | — | no |
| 4 | 4 | 2 (12951) | NDLS → BCT | no |
| 5 | 4 | 2 (12951) | NDLS → BCT | no |
| 6 | 2 | 2 (12951) | NDLS → BCT | yes |

Journey 1 belongs to user 1 and is an older manual journey, not part of this
test run.

**Update:** journey id 6 (user 2) was removed on 2026-12-10 during the final
browser check of the new delete control. The API and the page now show an empty
saved-journey list for that account.

## 4. Journey history from tests

| History id | User | Train | Delay |
|---|---|---|---|
| 19 | 3 | 2 | 0 |
| 20 | 4 | 2 | 12 |

History rows 1–18 belong to user 1 and were created by older test runs that
used the development database before test isolation was added. They are kept
as-is; they are not part of this pass.

## 5. Tracking subscriptions

| Id | User | Train | Active |
|---|---|---|---|
| 1 | 3 | 1 (12002) | no |
| 2 | 4 | 1 (12002) | no |

## 6. Digital Twin simulations

| Id | Train | Name | Delay | Created |
|---|---|---|---|---|
| 6 | 2 (12951) | Smoke run | 45 | 2026-12-10 20:13:48 |

Simulations 1–5 (train 1, 30 minutes) were made in earlier UI sessions, not by
this test run.

## 7. Suggested cleanup (needs your approval)

Delete in this order so foreign keys stay valid:

1. `community_report_votes` where `user_id in (3,4)` or `report_id in (1)`.
2. `community_reports` where `id in (1)` (report 2 belongs to the real UI account, keep or remove by your choice).
3. `journeys` where `id in (2,3,4,5,6)`.
4. `journey_history` where `id in (19,20)`.
5. `tracking_subscriptions` where `id in (1,2)`.
6. `simulation_scenarios` where `id = 6`.
7. `refresh_tokens`, `email_verifications`, `notification_preferences`,
   `notifications` where `user_id in (3,4)`.
8. `users` where `id in (3,4)`.

No production data exists in this repository, and no live user account was
touched.

## 8. Prevention

- The test suite now uses `test_railsetu.db` and drops/recreates its own tables.
- API smoke scripts should run against that file (`DATABASE_URL` override) or a
  temporary copy, not the development database.
