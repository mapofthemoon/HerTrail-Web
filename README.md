# HerTrail — JWT Authentication and Protected Frontend

HerTrail is a Django and React hiking application that
uses PostgreSQL, Django REST Framework, JWT authentication,
and Docker Compose.

## Technologies

- Python / Django
- Django REST Framework
- Simple JWT
- PostgreSQL 16
- React + Vite
- Docker Compose

## Main Features

- Signup and login
- JWT access and refresh tokens
- Protected Profile and My Hikes pages
- Update username and email
- Change password
- Create, read, edit, and delete group hikes
- Favorite trails (many-to-many relationship)
- Authenticated REST API CRUD
- Public GET API endpoints
- Loading and error handling

## Database Relationships

- User ↔ UserProfile: one-to-one
- Trail → GroupHike: one-to-many
- GroupHike → HikeParticipant: one-to-many
- UserProfile ↔ Trail: many-to-many
- SafetyPlan ↔ BuddyWatch: one-to-one

## Setup

1. Clone the repository.
2. Copy `.env.example` to `.env`.
3. Set POSTGRES_PASSWORD and a unique DJANGO_SECRET_KEY.
4. Run:

    docker compose up -d --build

5. Load sample data:

    docker compose exec web python manage.py seed_hertrail

6. Open the frontend:

    http://localhost:5173

7. Open the backend:

    http://localhost:8000

## Docker Services

- frontend: React/Vite, port 5173
- web: Django/DRF, port 8000
- db: PostgreSQL, internal port 5432

## Authentication

Signup:
POST /api/auth/signup/

Login:
POST /api/auth/login/

Refresh:
POST /api/auth/token/refresh/

Logout:
POST /api/auth/logout/

Current user:
GET /api/auth/me/

Update current user:
PATCH /api/auth/me/

Change password:
POST /api/auth/change-password/

Authenticated requests use:

Authorization: Bearer <access_token>

## API Resources

- /api/v2/trails/
- /api/v2/hikes/
- /api/v2/registrations/
- /api/v2/safety-plans/
- /api/v2/buddy-watches/

The resources support CRUD operations.
Read-only public access is available where appropriate.

## Demo Data

Run:

    docker compose exec web python manage.py seed_hertrail

The management command creates at least 10 records in
each main application table.

Development-only sample account:

Username: hertrail_demo_1
Password: HerTrailDemo2026!

Never use these sample credentials for production.

## Postman

Import HerTrail_Final.postman_collection.json.

Test signup, login, token refresh, authentication
permissions, CRUD, validation, related data, and logout.

## Security Notes

- Unsafe API methods require JWT authentication.
- Group hike edits are restricted to their owners or staff.
- Safety-plan APIs are scoped to their owners.
- Passwords are stored using Django's password hashing.
- Real secrets are kept in the private .env file.
- This project uses development servers for local coursework.

## Run Checks

    docker compose ps
    docker compose exec web python manage.py check
    docker compose exec frontend npm run build

## Stop Services

    docker compose down

Do not use `docker compose down -v` unless intentionally
removing the PostgreSQL volume and its stored data.