# HerTrail REST API Documentation

## Project
HerTrail is a hiking web application built with Django,
Django REST Framework, PostgreSQL and Docker.

Base URL: http://localhost:8000/api/v2/

## Database Models

1. Trail — stores hiking locations and coordinates.
2. GroupHike — stores organized hikes.
3. HikeParticipant — stores participant registrations.

Relationships:
- Trail → GroupHike: one-to-many
- GroupHike → HikeParticipant: one-to-many

## API Endpoints

| Method | Endpoint | Description | Success |
|---|---|---|---|
| GET | trails/ | List trails | 200 |
| POST | trails/ | Create trail | 201 |
| GET | trails/{id}/ | Retrieve trail | 200 |
| PUT | trails/{id}/ | Replace trail data | 200 |
| PATCH | trails/{id}/ | Update trail fields | 200 |
| DELETE | trails/{id}/ | Delete trail | 204 |
| GET | trails/{id}/hikes/ | List hikes for a trail | 200 |
| GET | trails/{id}/stats/ | Trail event statistics | 200 |
| GET | trails/difficulties/ | Count trails by difficulty | 200 |
| GET | hikes/ | List group hikes | 200 |
| POST | hikes/ | Create group hike | 201 |
| GET | hikes/{id}/ | Retrieve group hike | 200 |
| PUT | hikes/{id}/ | Replace hike data | 200 |
| PATCH | hikes/{id}/ | Update hike fields | 200 |
| DELETE | hikes/{id}/ | Delete group hike | 204 |
| GET | hikes/upcoming/ | List upcoming hikes | 200 |
| GET | hikes/{id}/participants/ | List public participants | 200 |
| POST | hikes/{id}/participants/ | Register participant | 201 |
| GET | hikes/{id}/availability/ | Get remaining spots | 200 |

## Path Parameters

{id}: Positive integer ID of the requested record.

## Request Bodies

### Create or update a Trail
Required: name, location, difficulty, distance_km,
duration_minutes, description.
Optional: latitude and longitude (provide together).

Example:
{
  "name": "Test Trail",
  "location": "Almaty",
  "difficulty": "easy",
  "distance_km": 4.5,
  "duration_minutes": 120,
  "description": "A hiking trail",
  "latitude": 43.18,
  "longitude": 77.08
}

Response: Trail JSON object containing the generated ID.

### Create or update a GroupHike
Required: trail, title, organizer_name, date, meeting_time.
Optional: max_spots (default 6), description.

Example:
{
  "trail": 1,
  "title": "Morning Hike",
  "organizer_name": "Organizer",
  "date": "2027-05-15",
  "meeting_time": "09:00",
  "max_spots": 6,
  "description": "Group hiking event"
}

Response: GroupHike JSON object containing ID,
trail_name and spots_left.

### Register a Participant
Required: nickname, email.
Optional: show_in_list (default false).
The hike ID is provided in the URL.

Example:
{
  "nickname": "TestHiker",
  "email": "testhiker@example.com",
  "show_in_list": true
}

Response: Registration ID, nickname and show_in_list.
Email is not returned in the response.

## GET Responses

- List endpoints return JSON arrays of model objects.
- Trail hikes returns an array of GroupHike objects.
- Upcoming hikes returns an array ordered by date and time.
- Participants returns an array containing only opted-in
  participant IDs and nicknames.
- Availability returns hike_id, title, max_spots,
  registered and spots_left.
- Trail statistics returns trail_id, trail_name,
  total_hikes and total_registrations.
- Difficulties returns a "difficulties" array
  with difficulty labels and counts.

## HTTP Status Codes

200 — Successful GET, PUT or PATCH.
201 — Resource created successfully.
204 — Resource deleted successfully, no response body.
400 — Invalid data, duplicate nickname, full or past hike.
404 — Resource not found.
405 — HTTP method not supported.
409 — Attempt to delete a protected Trail.

## Validation

- Distance and duration must be positive.
- Latitude and longitude must be within valid ranges.
- Group hike dates cannot be in the past when submitted.
- Maximum hike capacity must be between 2 and 12.
- Capacity cannot be reduced below existing registrations.
- Duplicate nicknames are rejected within the same hike.
- Registrations are rejected if the hike is full or past.
- Only opted-in participant nicknames are publicly returned.

## Notes

The API uses Django REST Framework ModelViewSets,
ModelSerializers, routers and custom actions.

The database uses PostgreSQL through Django ORM.

This is a local academic API. Write operations currently
allow anonymous requests and require authentication and
authorization before any production deployment.
