# HerTrail — Endterm Web Project

HerTrail is a hiking community and safety planning web application. Explore trails and an interactive map, organize or join group hikes, save favorites and create personal return check-in plans.

## Architecture

- **Frontend:** React + Vite, React Router, Leaflet/OpenStreetMap. All HTTP requests go through `frontend/src/api.js`.
- **Backend:** Django REST Framework, SimpleJWT, Django ORM.
- **Database:** PostgreSQL 16 (Docker Compose), SQLite only as an optional local/test fallback.
- **Safety notifications:** periodic Django management command; optional authenticated scheduler endpoint for hosted deployments.
- **Email:** console backend by default (simulated delivery for local demos), configurable SMTP or Brevo HTTP API. No registration welcome email.

### Database relationships
- User → UserProfile (one-to-one); UserProfile ↔ Trail (many-to-many favorites).
- Trail → GroupHike and SafetyPlan (one-to-many, protected deletion).
- GroupHike → HikeParticipant (one-to-many); User → HikeParticipant and GroupHike.
- User → SafetyPlan (one-to-many); SafetyPlan → BuddyWatch (one-to-one).

### Guest and authenticated access

Guests can browse/search/filter/sort/paginate trails and community hikes and explore the map. Registered users manage their profile, favorites and their own hikes, join/leave hikes, contribute trail records, and create/edit/check in/delete their personal safety plans. Hike writes are restricted to the organizer or staff; safety plans/locations and registrations are owner-scoped. The trail catalog is a shared catalog: registered users can contribute, edit and delete unreferenced trails.

## Run locally (Docker)

1. Copy `.env.example` to `.env`.
2. Replace the PostgreSQL password and Django secret. Generate a secret with `python3 -c 'import secrets; print(secrets.token_urlsafe(48))'`.
3. Run:

   ```sh
   docker compose up -d --build
   docker compose exec web python manage.py seed_hertrail
   docker compose ps
   ```

4. Open **http://localhost:5173** and register an account. API: http://localhost:8000.

The seed command only loads the original example trails; it does not create accounts or demo credentials. Existing database records are retained. Sample trail information is inherited from the original project and not independently route-verified.

The `safety-worker` container calls `check_safety_plans` every minute after the backend is healthy. To trigger a check manually, run:

```sh
docker compose exec web python manage.py check_safety_plans
docker compose logs -f safety-worker web
```

Emails print to the console by default, so local tests do not send real email. To enable real delivery, set a verified sender in `DEFAULT_FROM_EMAIL` and use either:
- `BREVO_API_KEY` from an approved Brevo transactional account (recommended for free hosting); or
- `EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend` and your private SMTP settings (`EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_USE_TLS`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`).

Do not commit `.env`, real credentials, or user data. Default console mode records successful *simulated* sends only in debug/local mode; in production without a configured real provider, notifications are disabled. Do not interpret simulation as real delivery.

## Safety demonstration

1. Log in; create a Safety Plan with a selected trail, future return time and an email address in your profile. An optional trusted contact should agree to receiving alerts.
2. Choose location-sharing consent if wanted. Start tracking explicitly, grant browser permission and keep the safety page open. The server stores only the latest uploaded point and timestamp. Offline, the most recent pending point is retained in this tab's session storage; the page retries on reconnection. Closing the tab can lose pending points; browsers may pause location collection.
3. Copy the unguessable Buddy Watch status link and share it privately. It contains the hike/status and return time, never contact email or coordinates. Deleting the plan or BuddyWatch invalidates the link.
4. At the expected return time the worker attempts a reminder to the hiker. At the end of the 15-minute grace period, if no check-in arrived, it attempts a single overdue alert to the trusted contact (otherwise the hiker), including the timestamped last position only if sharing is enabled. Failed delivery attempts may be retried.
5. Press **I'm back safely**. A check-in is idempotent: the server marks the plan complete, stops tracking, clears its stored point and attempts a confirmation email. A trusted contact who received an overdue alert also receives a resolution message.

The status link and email alerts are an aid, not emergency monitoring or guaranteed delivery. GPS coordinates are supplied by the browser and can be inaccurate. HerTrail cannot transmit new positions without internet and is not a rescue service. A real deployment needs much stronger reliability, monitoring, authentication of contact consent, retention and privacy controls.

## Endterm browsing

The Trail and GroupHike list endpoints return a paginated JSON object:
`count`, `next`, `previous`, `results`.

Examples:
```
GET /api/v2/trails/?search=Almaty&difficulty=easy&ordering=distance_km&page=1&page_size=2
GET /api/v2/hikes/?upcoming=true&ordering=date&page=1
GET /api/v2/hikes/?mine=true
```

Browser controls use the URL as their state (e.g. `/trails?difficulty=easy&page=2`), so reload and browser Back/Forward preserve the chosen filters. The map loads all trail pages from the same REST API.

## API documentation and testing

- [API documentation](api_documentation.md)
- `HerTrail_Final.postman_collection.json`: import into Postman and run the folders in order against a **local test database**. The collection creates its own disposable user with random per-run credentials. It tests JWT flows, CRUD, query parameters, relations, location and check-in. Never export populated token/password variables.
- Run Django tests and frontend build:
  ```sh
  docker compose exec web python manage.py test
  docker compose exec frontend npm run build
  ```

## Free deployment

See [DEPLOYMENT.md](DEPLOYMENT.md). The Render blueprint is included but does not automatically create or connect external accounts. Deployment requires a Neon database, Render services and an optional verified transactional email provider and scheduler.

## Stop

`docker compose down` stops the services; **do not use `-v`** unless you intentionally want to delete the PostgreSQL volume.
