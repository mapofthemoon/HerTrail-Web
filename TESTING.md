# Verification report

Source: the supplied HerTrail-Web-main ZIP (commit reference 5d10e2079b19e76632417b7520a8dd9357ed5923). The endterm candidate was developed in a separate copy; no GitHub branch, commit or push was made.

## Passed in the development workspace

- Django system check and migration consistency check: no issues / no missing migration.
- Django migration run against SQLite and 8 automated API test cases: all passed.
- Final Postman collection run via Newman: **80 requests, 101 assertions, zero failures**.
- React/Vite production build: successful.
- Headless Chromium smoke tests using the production build and local Django API: signup/login, trail pagination persisted on reload, Leaflet markers, opt-in simulated GPS upload, safe-return check-in and point cleared; zero JavaScript errors after fixes.
- Additional browser test: favorite add/remove, create/update/delete trail, query search, group hike create/update/delete, community join/leave and opted-in participant list, logout and protected route redirect; zero JavaScript errors.

## Still requires external verification

- Docker daemon and live PostgreSQL container were not available in this workspace. Compose files were prepared for local PostgreSQL and a periodic safety worker, but the database integration was tested using Django's SQLite fallback only.
- Real email delivery and external scheduler operation require the user's own configured provider and verified sender. Tests used console/locmem email and test-only credentials; no real messages were sent.
- Live map tile delivery depends on OpenStreetMap availability; the browser tests verified the Leaflet map and three loaded markers, not every remote tile.
- The simulated GPS browser test verifies the upload/check-in flow, not a real phone or outdoor offline session.
- Render/Neon/Brevo/scheduler setup has not been deployed. Follow DEPLOYMENT.md after reviewing the source.

The free prototype is not suitable for dependable emergency monitoring.
