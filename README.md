# Freelance Marketplace API

[![API checks](https://github.com/liamshahgholidev/freelance-marketplace-api/actions/workflows/ci.yml/badge.svg)](https://github.com/liamshahgholidev/freelance-marketplace-api/actions/workflows/ci.yml)

A compact, independent backend engineering project implementing the core workflow of a freelance marketplace: clients post projects, freelancers submit proposals, and the project owner decides which proposal to accept.

The purpose is to demonstrate API design, authentication, role- and object-level authorization, relational data modeling, transaction boundaries, database constraints and automated tests — not a production marketplace.

## What it demonstrates

- **Authentication:** JWT access and refresh tokens; Django password validation and hashing.
- **Authorization:** Client and freelancer roles; project owners alone can view or decide proposals. Ownership and status cannot be assigned via client-supplied create payloads.
- **Data integrity:** One proposal per freelancer per project, positive prices, and at most one accepted proposal per project are enforced by the database.
- **Workflow:** Proposals begin pending. Accepting one closes the project to new proposals and rejects its other pending proposals. Decided proposals cannot be changed.
- **API quality:** Paginated project/proposal lists, predictable error responses, and interactive Swagger and ReDoc documentation.
- **Verification:** Automated authorization, validation, JWT, workflow and database-constraint tests; GitHub Actions runs system checks, migration checks and tests.

## Run locally

Python 3.12 is recommended. Clone the repository first:

```bash
git clone https://github.com/liamshahgholidev/freelance-marketplace-api.git
cd freelance-marketplace-api
```

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
# Generate a fresh local secret. Do not commit it.
export DJANGO_SECRET_KEY="$(python -c 'import secrets; print(secrets.token_urlsafe(48))')"
python manage.py migrate
python manage.py runserver
```

On Windows PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
$env:DJANGO_SECRET_KEY = python -c "import secrets; print(secrets.token_urlsafe(48))"
python manage.py migrate
python manage.py runserver
```

Open [Swagger](http://127.0.0.1:8000/swagger/) or [ReDoc](http://127.0.0.1:8000/redoc/).
Use the Swagger Authorize control with `Bearer <access-token>`.

## API endpoints

All API paths start with `/api/core/`.

| Method | Route | Access |
| --- | --- | --- |
| POST | signup/ | Public |
| POST | login/ | Public |
| POST | token/refresh/ | Public |
| GET | projects/ | Public, paginated |
| POST | projects/create/ | Client |
| POST | proposals/create/ | Freelancer |
| GET | projects/{id}/proposals/ | Project owner |
| POST | proposals/{id}/update-status/ | Project owner |

Decisions accept `{"status": "accepted"}` or `{"status": "rejected"}`. A duplicate, closed-project submission or invalid state transition receives HTTP 409 Conflict. Missing resources return 404, unauthorized write requests return 401/403, and invalid inputs return 400.

## Architecture and schema

- [Architecture and proposal state machine](docs/architecture.md)
- [Generated Swagger / OpenAPI 2.0 schema](docs/openapi.json)
- [Security scope and configuration](SECURITY.md)

## Tests

```bash
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py test
python manage.py generate_swagger /tmp/freelance-api-schema.json --overwrite
```

Tests cover role and ownership boundaries, JWT authentication, input validation, workflow transitions, constraints and signup throttling. They create their own isolated database and synthetic users. No committed database, credentials or real user data are required.

## Design & limitations

- Django 5.2 LTS, Django REST Framework, Simple JWT, SQLite and drf-yasg.
- Database uniqueness constraints provide a final safeguard; transaction boundaries and project row locking coordinate decisions on databases supporting row-level locks. SQLite is used for convenient local demos, not as a production concurrency benchmark.
- Throttling is intentionally basic, using DRF's local default cache. Production requires a shared cache, TLS, secure cookies, rate-limiting infrastructure, a production database/server and a deployment-specific security review.
- The example does not include payments, messaging, contracts or a frontend.

`DJANGO_DEBUG` is off by default, secrets must come from the environment, and local database/cache files are ignored. The `.env.example` documents the variables; set them in your shell or deployment environment (the example does not auto-load dotenv files).
