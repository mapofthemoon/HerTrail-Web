# Free deployment (student demonstration)

This configuration is prepared for free-tier hosting, not a verified live deployment. Free providers may sleep, throttle, change limits, fail, or require account verification. Never use the student demo for real emergency monitoring.

## 1. Database: Neon PostgreSQL

Create a free Neon project in your own account. Copy a PostgreSQL connection string with TLS required into the private Render environment variable `DATABASE_URL`. Do not put the connection string in Git, frontend source, the README, or Postman. The code uses `dj-database-url` when DATABASE_URL is present; local Docker still uses POSTGRES_* settings.

## 2. Backend: Render Docker web service

- Create a free Docker Web Service connected to the reviewed GitHub branch (or manually use the included `render.yaml` blueprint).
- Root directory: project root; Dockerfile: `./Dockerfile`.
- Set `DJANGO_SECRET_KEY` to a unique random secret and `DJANGO_DEBUG=false`.
- Set `DATABASE_URL` to the Neon connection string.
- Set `FRONTEND_URL` and `CORS_ALLOWED_ORIGINS` to the exact deployed UI origin, with https and no trailing slash. Render's external hostname is automatically allowed.
- Configure `BREVO_API_KEY` and `DEFAULT_FROM_EMAIL` privately when you have an approved provider and verified sender. Render free web instances block SMTP ports, so use the Brevo HTTPS API for real delivery. Without a configured live provider, production notification attempts are disabled rather than printed to cloud logs.
- Set `SAFETY_CRON_SECRET` to a unique random secret (separate from JWT signing).
- The Docker image runs migrations, collects static assets and starts Gunicorn automatically. Confirm the root endpoint returns the service status; then test `/api/v2/trails/`.
- Seed the original trail catalog using a local one-off `python manage.py seed_hertrail` against the authorized deployed database, or add trails through the authenticated UI. Never share a demo password.

## 3. Frontend: Render Static Site

- Same repo/branch, root directory `frontend`.
- Build command: `npm ci && npm run build`.
- Publish directory: `dist`.
- Set `VITE_API_URL` to the exact backend HTTPS URL (no trailing slash). This is a public URL, NOT a secret.
- Rewrite `/*` to `/index.html` (already in blueprint). This enables React routes and query parameters after reload.
- After changing VITE_API_URL rebuild the frontend. After knowing the frontend URL, set the backend FRONTEND_URL and CORS_ALLOWED_ORIGINS and redeploy.

## 4. Scheduled overdue checks

Render free services do not run a persistent paid worker, so configure a free external scheduler such as cron-job.org in your own account. Create a POST request to:
```
https://YOUR-API.onrender.com/api/safety/check-due/
```
Set header `Authorization: Bearer YOUR_SAFETY_CRON_SECRET` privately. Schedule periodically (e.g. every 5 minutes for a student demo). Run a test execution and check that a 200 response contains reminder/overdue/failed counts. 403 indicates missing/incorrect secret. 503 indicates a delivery failure and the next check may retry.

Free web instances can sleep and scheduled requests can time out or be delayed. Check-in and GPS uploads require a connection; an overdue email can contain only the last accepted point before the outage. Configure account billing limits and monitor service usage. Alert timing/delivery is not guaranteed.

## 5. Verify before giving the URL to the teacher

- Sign up, login, logout; reload a protected page.
- Public trail/map access, backend search/filter/sort/pagination and persisted URL.
- Create/edit/delete trail and group hike; join/leave a group hike.
- Create a safety plan with a test inbox you control. Check reminder, safe check-in, overdue notification and privacy of buddy status. Do not send unsolicited alerts.
- Confirm HTTPS GPS permission (mobile browser behavior varies).
- Confirm free-tier limits and any sender verification requirements in the provider dashboards.

Official setup/limits: https://render.com/docs/free, https://render.com/docs/static-sites, https://neon.com/docs/introduction/plans, https://help.brevo.com/hc/en-us/articles/208580669-FAQs-What-are-the-limits-of-the-Free-plan, https://cron-job.org/en/faq/
