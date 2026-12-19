# HerTrail REST API (Endterm)

Local base URL: `http://localhost:8000`. JSON request bodies use `Content-Type: application/json`. For private requests, add `Authorization: Bearer <access_token>`. Database relationships are represented by integer IDs.

## Authentication and profile

| Method | Path | Access | Request / response |
|---|---|---|---|
| POST | /api/auth/signup/ | Public | username, email, password → 201 user |
| POST | /api/auth/login/ | Public | username, password → 200 access, refresh |
| POST | /api/auth/token/refresh/ | Refresh token | refresh → 200 access |
| POST | /api/auth/logout/ | Auth | refresh → 200 blacklist refresh |
| GET | /api/auth/me/ | Auth | 200 current user |
| PATCH | /api/auth/me/ | Auth | username and/or email → 200 user |
| DELETE | /api/auth/me/ | Auth | 204 delete own account |
| POST | /api/auth/change-password/ | Auth | old_password, new_password → 200; refresh tokens blacklisted |
| GET | /api/auth/favorites/ | Auth | 200 array of favorite trails |
| POST | /api/auth/favorites/ | Auth | trail_id → 201 |
| DELETE | /api/auth/favorites/{trail_id}/ | Auth | 204 |

JWT access lasts 15 minutes; refresh lasts one day. Logout blacklists the refresh token, while already issued access tokens may remain valid until expiration. No hardcoded demo accounts or registration emails.

## Resource endpoints

For each resource listed below, standard endpoints are:
- GET `/api/v2/{resource}/` list (200)
- POST `/api/v2/{resource}/` create (201)
- GET `/api/v2/{resource}/{id}/` detail (200)
- PUT/PATCH `/api/v2/{resource}/{id}/` replace/update (200)
- DELETE `/api/v2/{resource}/{id}/` delete (204)

| Resource | List/read | Create/update/delete | Writable fields |
|---|---|---|---|
| trails | Public | Auth | name, location, difficulty, distance_km, duration_minutes, description, latitude, longitude |
| hikes | Public | Auth create; organizer/staff edit/delete | trail, title, organizer_name, date, meeting_time, max_spots, description |
| registrations | Own records (staff can access all) | Auth, scoped to own records | hike, nickname, email, show_in_list |
| safety-plans | Owner only | Owner only | trail, nickname, expected_return, trusted_contact_email, location_sharing |
| buddy-watches | Plan owner | Plan owner | plan |

Safety-plan completion and coordinates are read-only on normal CRUD; dedicated actions below update them. A BuddyWatch is created automatically when a plan is created. An explicitly deleted BuddyWatch can be recreated with POST; deleting a safety plan cascades to its watch. Existing historical plans cannot be edited except to revoke location sharing. Deletion cancels future scheduling.

### Trail validation

Distance and duration must be positive. Difficulty: easy, moderate, medium, hard. Latitude and longitude are optional but must be provided as a pair; valid ranges ±90 and ±180. Trails referenced by hikes/safety plans are protected from deletion (409).

### Hike and registration validation

Hike dates cannot be in the past, capacity 2–12, and a trail needs coordinates. Capacity cannot be set below the existing registration count. A user cannot join twice, join a full/past hike, or re-use a nickname within a hike. Participant emails are not publicly returned.

## Query parameters

Both public list endpoints support `search`, `ordering`, `page` (positive integer), and `page_size` (1–100, default 6). Invalid supported parameter values return 400; out-of-range pages return 404. A valid search with no matching records returns 200 with zero results. Sorting uses stable ID tie-breaking. Filters occur in the database before pagination.

| Trail list parameter | Meaning |
|---|---|
| search | Case-insensitive name, location, or description |
| difficulty | Case-insensitive exact match |
| location | Case-insensitive substring |
| max_distance | Maximum distance in km, non-negative |
| ordering | name, distance_km, duration_minutes, id; prefix - for descending |

| Hike list parameter | Meaning |
|---|---|
| search | Case-insensitive title, trail name or description |
| trail | Exact trail ID |
| upcoming | true to show hikes today or later |
| mine | true requires authentication and filters by creator |
| ordering | date, title, id; prefix - for descending |

Example response:
```json
{
  "count": 3,
  "next": "http://localhost:8000/api/v2/trails/?page=2&page_size=2",
  "previous": null,
  "results": [
    {"id": 1, "name": "Example trail", "location": "Almaty", "difficulty": "easy", "distance_km": 5, "duration_minutes": 90, "description": "Example", "latitude": 43.16, "longitude": 77.06}
  ]
}
```
(An illustrative partial results array.)

## Related data

| Method | Endpoint | Access |
|---|---|---|
| GET | /api/v2/trails/{id}/hikes/ | Public, related hike array |
| GET | /api/v2/trails/{id}/stats/ | Public, counts |
| GET | /api/v2/trails/difficulties/ | Public, difficulty counts |
| GET | /api/v2/hikes/upcoming/ | Public, array |
| GET | /api/v2/hikes/{id}/participants/ | Public, opted-in nicknames only |
| POST | /api/v2/hikes/{id}/participants/ | Auth, join with nickname, email, show_in_list |
| GET | /api/v2/hikes/{id}/availability/ | Public, capacity and remaining spots |

## Safety actions

| Method | Endpoint | Access / result |
|---|---|---|
| POST | /api/v2/safety-plans/{id}/check_in/ | Owner; 200 current completed plan, idempotent |
| POST | /api/v2/safety-plans/{id}/location/ | Owner; 200 plan with latest accepted location; 400 if consent disabled/completed or payload invalid |
| GET | /api/safety/buddy/{token}/ | Private bearer-link capability, 200 limited status only; no email or GPS |
| POST | /api/safety/check-due/ | Dedicated scheduler secret bearer; 200 counts, 403 missing/incorrect secret, 503 if some delivery failed |

Example create safety plan (replace date with a future ISO timestamp):
```json
{
  "trail": 1,
  "nickname": "Hiker",
  "expected_return": "2027-01-10T12:00:00Z",
  "trusted_contact_email": "trusted@example.test",
  "location_sharing": true
}
```

Example location update (replace timestamp with the actual captured time):
```json
{
  "latitude": 43.16,
  "longitude": 77.06,
  "accuracy_m": 15,
  "recorded_at": "2026-12-19T06:00:00Z"
}
```

Older timestamps cannot overwrite new points. Future timestamps beyond five minutes are rejected. GPS is opt-in and not guaranteed. Revoking sharing or completing a plan clears the stored point.

Status is calculated from completion and the 15-minute grace period. Notification timestamps record successful provider acceptance (or simulated console send in local mode), not proof that a recipient has read the email. The scheduler locks the plan row during processing, skips already-notified plans and retries failures.

## Errors

| Code | Meaning |
|---:|---|
| 200 | Successful read/update/action |
| 201 | Created |
| 204 | Deleted |
| 400 | Invalid request, validation or business rule |
| 401 | Missing/invalid JWT |
| 403 | Permission denied / scheduler secret invalid |
| 404 | Missing or inaccessible resource / invalid page |
| 409 | Trail protected by related records |
| 503 | Some scheduled deliveries failed |

## Postman

Import the included collection and execute folders sequentially on a local disposable database. It creates unique accounts and temporary resources, and captures generated IDs/tokens. The Django test suite separately checks overdue scheduling/retry and permissions without sending real emails.
