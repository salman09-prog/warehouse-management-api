
# Warehouse Management System — API

Django REST Framework backend for a warehouse management application. The API handles authentication, role-based permissions, warehouse locations, pallet operations, shuttle information, occupancy analytics and user administration.

## Related repositories and deployment

- **Frontend repository:** https://github.com/salman09-prog/warehouse-management-ui
- **Backend repository:** https://github.com/salman09-prog/warehouse-management-api
- **Hosted frontend:** https://warehouse-management-ui-nine.vercel.app
- **Hosted API:** https://warehouse-management-api-3yrh.onrender.com
- **Health check:** https://warehouse-management-api-3yrh.onrender.com/health/

## Technology stack

- Python 3.13.x (developed and tested with Python 3.13.2)
- Django 5.2.19
- Django REST Framework 3.18.3
- SQLite for local evaluation
- PostgreSQL for hosted deployment
- Session-based authentication
- Django migrations for database schema management

## Prerequisites

- Python 3.13.x
- pip
- Git

PostgreSQL is not required for local evaluation because SQLite is supported.

## Local installation

### 1. Clone the repository

```bash
git clone https://github.com/salman09-prog/warehouse-management-api.git
cd warehouse-management-api
```

### 2. Create and activate a virtual environment

Windows PowerShell:

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
```

macOS / Linux:

```bash
python3.13 -m venv .venv
source .venv/bin/activate
```

### 3. Install dependencies

```bash
python -m pip install --upgrade pip
pip install -r requirements.txt
```

## Environment variables

The application reads configuration directly from environment variables.

| Variable | Purpose |
|---|---|
| `DJANGO_DEBUG` | Enables or disables Django debug mode. Defaults to `True`. |
| `DJANGO_SECRET_KEY` | Django secret key. Set a secure value outside local development. |
| `DJANGO_ALLOWED_HOSTS` | Comma-separated allowed hostnames. |
| `SQLITE_PATH` | SQLite database file path used when `DATABASE_URL` is not set. |
| `DATABASE_URL` | Optional database connection URL. When provided, it takes precedence over SQLite. |
| `CORS_ALLOWED_ORIGINS` | Comma-separated frontend origins allowed by CORS. |
| `CSRF_TRUSTED_ORIGINS` | Comma-separated trusted origins for CSRF validation. |
| `EVAL_ADMIN_USERNAME` | Evaluation admin username. |
| `EVAL_ADMIN_PASSWORD` | Evaluation admin password. |
| `EVAL_AUDITOR_USERNAME` | Evaluation auditor username. |
| `EVAL_AUDITOR_PASSWORD` | Evaluation auditor password. |
| `EVAL_TECHNICIAN_USERNAME` | Evaluation technician username. |
| `EVAL_TECHNICIAN_PASSWORD` | Evaluation technician password. |

If `DATABASE_URL` is not configured, the application uses SQLite.

The SQLite database path is selected in this order:

1. `SQLITE_PATH`, when provided.
2. `db.sqlite3` in the backend repository root, otherwise.

For local evaluation, use a separate disposable SQLite database file when testing a fresh setup.

The application does not automatically load a `.env` file. Environment variables must be available to the Django process.

## Configure local evaluation credentials

The demo seed command requires all six `EVAL_*` environment variables.

Use three different usernames and three different disposable passwords. Each password must contain 12–128 characters and no whitespace.

The expected demo usernames are:

- `demo_admin`
- `demo_auditor`
- `demo_technician`

The assessment evaluator supplies its own six `EVAL_*` values. Do not hardcode evaluation passwords in the repository.

When running the seed command yourself, supply your own disposable local credentials through your terminal environment.

## Database migrations

Apply migrations before seeding demo data:

```bash
python manage.py migrate --noinput
```

## Initialize demo data

Run:

```bash
python manage.py seed_demo
```

This command initializes or updates the evaluation data.

It performs the following operations:

- Creates or updates the three demo accounts using the supplied `EVAL_*` environment variables.
- Assigns Admin, Auditor and Technician roles.
- Creates the 5×5 warehouse grid containing 25 locations, including A1 as the transfer point.
- Creates the initial sample pallets and their movement records.
- Creates the shuttle record.
- Creates six preceding days of synthetic occupancy history.
- Creates or updates the current day's occupancy snapshot using the actual warehouse stock.

### Seeding behaviour

The seed command is designed to be repeatable.

- Existing demo accounts are updated with the supplied credentials and roles.
- Existing non-demo accounts are not overwritten.
- Existing valid warehouse locations are preserved.
- Existing shuttle status and battery values are preserved.
- Existing sample pallet stock states are preserved, including previously unloaded sample pallets.
- Existing historical snapshots are not recreated or unnecessarily overwritten.

The command uses a database transaction. An integrity conflict causes the operation to roll back and report an error rather than silently deleting existing records.

## Start the API

Run the backend using:

```bash
python manage.py runserver 127.0.0.1:8000 --noreload
```

The API will be available at:

`http://127.0.0.1:8000/`

The unauthenticated health endpoint is:

`http://127.0.0.1:8000/health/`

It returns HTTP 200 when the Django application is responding.

## API route overview

### Authentication

| Method | Endpoint | Description |
|---|---|---|
| GET | `/api/auth/csrf/` | Obtain CSRF cookie/token |
| POST | `/api/auth/login/` | Log in |
| POST | `/api/auth/logout/` | Log out |
| GET | `/api/auth/me/` | Get current authenticated user |

### Warehouse

| Method | Endpoint | Description |
|---|---|---|
| GET | `/api/warehouse/map/` | Get warehouse map and occupancy |
| GET | `/api/warehouse/locations/<code>/` | Get location details |
| GET | `/api/warehouse/pallets/` | List pallets |
| GET | `/api/warehouse/pallets/<id>/` | Get pallet details |
| POST | `/api/warehouse/pallets/load/` | Load a pallet |
| POST | `/api/warehouse/pallets/unload/` | Unload a pallet |
| GET | `/api/warehouse/shuttle/status/` | Get shuttle status |
| GET | `/api/warehouse/analytics/occupancy/` | Get occupancy history |

### User administration

User administration endpoints are available under:

`/api/admin/`

Access is restricted to Admin users.

## Authentication and permissions

The API uses Django REST Framework SessionAuthentication.

The frontend must preserve the authentication session cookie and send the appropriate CSRF token for protected write requests.

Backend permission checks enforce the application roles:

| Role | Permissions |
|---|---|
| Admin | Full access, including warehouse operations, dashboard and user administration |
| Auditor | Read-only warehouse inspection and occupancy dashboard |
| Technician | Warehouse inspection and pallet load/unload operations |

Frontend visibility is not treated as a security boundary. The API independently enforces permissions.

## Database: local and hosted environments

### Local evaluation

SQLite is used by default. The evaluator can provide `SQLITE_PATH` to control the database file location.

Example:

```powershell
$env:SQLITE_PATH = "$PWD\evaluation.sqlite3"
```

### Hosted deployment

The hosted application uses PostgreSQL through `DATABASE_URL`.

When `DATABASE_URL` is present, it takes precedence over SQLite configuration. Database connections use SSL when Django debug mode is disabled.

The hosted database is managed separately from the API server filesystem so that warehouse and account records are not dependent on an ephemeral application filesystem.

Local SQLite and hosted PostgreSQL use the same Django models and migrations.

## Evaluation setup

The assessment environment supplies all six `EVAL_*` environment variables.

After dependency installation and database migrations, run:

```bash
python manage.py seed_demo
```

The API repository includes an `evaluation.json` configuration to run this command automatically and use `/health/` as the readiness endpoint.

No hosted passwords or other secrets are stored in this repository.

## Notes and limitations

- Warehouse data is synthetic and intended for assessment demonstration.
- Warehouse operations complete immediately; no physical shuttle hardware is integrated.
- The shuttle status is database-backed but is not connected to physical hardware.
- Historical occupancy uses reproducible synthetic values for the six preceding days. The current day's snapshot represents actual current warehouse stock.
- Hosted free-tier services may experience cold starts or provider-imposed database expiry.

