# SPIMIS — Application Monorepo

Strategic Planning and Investment Management Information System, modelled on the work of the
Ministry of Planning and Strategic Investment (MPIE), Timor-Leste. A personal project, not an
official system of the ministry.

This folder contains the application source code. The high-level architecture is described one level up in `../README.md`. The requirement documents are kept by the project team outside this repository.

## 📁 Layout

| Path | What |
|---|---|
| `backend/` | Django + DRF API (Python 3.12, runs in Docker) |
| `frontend/` | Next.js (TypeScript) dashboard (Node 24, runs locally) |
| `infra/` | `docker-compose.yml` + env templates (Postgres/PostGIS, Redis, SeaweedFS, backend) |

## 🚀 Quick Start

### 1. Backend & Infrastructure (from `app/infra`)

Set up your environment and launch the backend services:

```bash
cp .env.example .env
docker compose up -d --build
```

Run database migrations and seed the system with initial data. Note that seed commands should be run in this specific order to resolve dependencies:

```bash
docker compose exec backend python manage.py migrate
docker compose exec backend python manage.py seed_roles
docker compose exec backend python manage.py seed_org
docker compose exec backend python manage.py seed_demo         # creates demo users
docker compose exec backend python manage.py seed_proposals    # seeds proposals
docker compose exec backend python manage.py seed_budget       # seeds budget & allocations
docker compose exec backend python manage.py seed_indicators   # seeds indicators
docker compose exec backend python manage.py seed_values       # seeds indicator actuals
```

**Backend Services Available:**
- **API Base:** `http://localhost:8001/api/`
- **Health Check:** `http://localhost:8001/api/health/`
- **Swagger UI:** `http://localhost:8001/api/schema/swagger-ui/`
- **Django Console:** `http://localhost:8001/console/` (Note: `/admin/` was renamed to `/console/` for security)
- **Object storage (SeaweedFS S3 API):** `http://127.0.0.1:8333` (access keys required; no anonymous access)

*(The backend is mapped to host port 8001 to avoid conflicts with port 8000.)*

### 2. Frontend (from `app/frontend`)

Set up the Next.js frontend:

```bash
cp .env.local.example .env.local
npm install
npm run dev
```

**Frontend Application:**
- **URL:** `http://localhost:3000`

### 🔑 Demo account (development only)

`seed_demo` creates demo accounts with a known password. It refuses to run in production. Sign in with:
- **Email:** `admin@spimis.tl`
- **Password:** `password`

## 🔐 Users, Roles & Permissions

* **Users:** Admin → Users. Resetting a password or deactivating a user signs them out on every device.
* **Permissions:** Admin → Roles & Permissions. Defaults are in `backend/apps/rbac/matrix.py`; changes made on the page are stored in the database, need a reason and appear in the audit log.
* **Self-approval is blocked:** whoever created or submitted a proposal cannot review, approve or reject it, whatever roles they hold (super administrators included). In a custom workflow, tick *maker allowed* only on the author's own steps.
* **Reasons are required:** requesting a revision or rejecting a proposal needs a comment, which the author receives in the notification. In a custom workflow, tick *comment required* on such steps.
* **Submitted proposals are locked:** they cannot be edited, moved on the map or deleted by anyone until a reviewer requests a revision. Approved and rejected proposals stay locked; implementation dates and progress are recorded under Projects.
* **Indicator values** entered by one person count only after another person approves them (*Data review*). Turn this off under System Settings.
* **Budget limits are hard:** allocations cannot exceed the ministry's ceiling for the year, and expenses cannot exceed the allocation.
* **Rate limits (per network address):** 120 sign-in requests a minute, 100 failed sign-ins an hour, 600 portal-settings requests a minute. An office can share one address; change them with `SIGN_IN_RATE`, `FAILED_SIGN_IN_RATE` and `PORTAL_SETTINGS_RATE`.
* **`TRUSTED_PROXY_COUNT`:** the number of reverse proxies in front of the backend (default 1 with the production settings). If it is wrong, everyone shares one address or addresses can be faked.
* **Django console (`/console/`):** same account lock, limits and two-factor code as the main sign-in page. Administrators who must use two-factor authentication set it up on the main page first.
* **Before going live:** `DJANGO_SETTINGS_MODULE=config.settings.prod`, HTTPS, a new random `DJANGO_SECRET_KEY`, `MFA_REQUIRED_FOR_ADMINS=true`, and no demo accounts.
* **Security level:** what is covered, against which standard, and what is still open is in `docs/security.md`.

## 🧪 Checks

`.github/workflows/checks.yml` runs these on every push. Before pushing, from `app/infra`:

```bash
docker compose exec backend ruff check .
docker compose exec backend python manage.py makemigrations --check --dry-run
docker compose exec backend python manage.py spectacular --validate --fail-on-warn --file /dev/null
docker compose exec backend python -m pytest
```

and from `app/frontend`:

```bash
npm run typecheck
npm run check:texts   # every text in English, Portuguese and Tetum
npm run build
```

The browser tests (`frontend/e2e`, Playwright) sign in, change the language, take a
proposal through its review, enter and approve a value and collect offline. They write
records, so run them only against a back end with throwaway data, never your
development database. The `browser` job in `checks.yml` shows how to start one on port
8011 with a production build of the pages on 3011. Then, from `app/frontend`:

```bash
npm run test:e2e      # uses the Chrome installed; E2E_CHANNEL=msedge for Edge
```

New texts go in `frontend/src/lib/text/`, with all three languages.

## 📚 Guides

Users, administrators, operations and personal data: [`docs/`](./docs).
