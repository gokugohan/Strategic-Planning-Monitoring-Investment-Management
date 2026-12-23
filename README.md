# SPIMIS — Strategic Planning and Investment Management Information System

The **Strategic Planning and Investment Management Information System (SPIMIS)** is a comprehensive enterprise platform developed for the Ministry of Planning and Strategic Investment (MPIE) in Timor-Leste. 

## 📖 Overview

SPIMIS is designed to unify the lifecycle of national development projects—from high-level strategic planning down to granular budget allocation, execution tracking, and performance monitoring. By consolidating previously siloed workflows and data sources, SPIMIS empowers government ministries with data-driven decision-making, operational transparency, and stringent accountability.

## 🚀 Core Modules

1. **Strategic Planning & Frameworks**
   Define and track hierarchical goals aligning with Sustainable Development Goals (SDGs), the National Strategic Development Plan (PEDN), and institutional programs.
   
2. **Project Proposals & Workflows**
   A robust engine for submitting, reviewing, and approving capital investment projects (PIP). Features a multi-state workflow (Draft → Submitted → Under Review → Approved / Rejected / Revision Requested).

3. **Budget & Financial Management**
   Manage funding sources (e.g., Infrastructure Fund), establish budget ceilings per ministry, and allocate funds directly to approved projects. Includes tracking for expenditures and execution rates.

4. **Monitoring & Evaluation (M&E)**
   Define KPIs and track quantifiable indicators linked to projects and strategic outcomes. Collect periodic actuals to measure impact and progress in real-time.

5. **Role-Based Access Control (RBAC)**
   Enterprise-grade authorization ensuring users can only interact with data pertinent to their role (e.g., Line Ministry Planners, National Directors, Reviewers, System Administrators).

6. **Security & Auditability**
   Every action in the system is immutably recorded in a comprehensive Audit Log. Data integrity is maintained via a global "Soft Delete" system and Recycle Bin, preventing accidental loss of critical institutional data.

## 🏗️ Architecture Stack

SPIMIS uses a decoupled frontend-backend architecture:

- **Frontend**: Next.js (TypeScript) providing a highly responsive, modern single-page dashboard experience. Styled with custom Bootstrap and tailored aesthetics.
- **Backend**: Python-based Django and Django Rest Framework (DRF) serving REST APIs.
- **Database**: PostgreSQL (with PostGIS for future geospatial mapping).
- **Caching & Storage**: Redis for high-performance caching, and SeaweedFS for S3-compatible document/attachment storage (access keys required, no anonymous access).
- **Infrastructure**: Fully Dockerized for seamless local development and production deployments.

## 💻 Getting Started

All application source code resides in the `/app` directory.

Please refer to the [Application Developer Guide (`app/README.md`)](./app/README.md) for step-by-step instructions on setting up the local development environment, starting the Docker services, and seeding the database with demo data.

## 🚂 Deployment (Railway & Vercel)

SPIMIS is designed to be easily deployed using modern cloud platforms. To fit perfectly within free tier limits, we recommend deploying the **Backend and Databases to Railway**, and the **Frontend to Vercel**. Here is a comprehensive step-by-step guide:

### 1. Database Provisioning
1. Create a new project in the Railway dashboard.
2. Click **New** -> **Database** and add a **PostgreSQL** database.
3. Click **New** -> **Database** and add a **Redis** database.
4. Wait for both databases to be provisioned. Railway will automatically generate credentials and connection URLs for them.

### 2. Deploying the Backend

> **Note for Free Tier Users**: Railway limits creating multiple services within 30 seconds to prevent spam. If you get a "creating projects too quickly" error, wait 60 seconds before adding the next service.

1. In your Railway project, click **New** -> **GitHub Repo** and select your SPIMIS repository.
2. Click on the new service block on the canvas, then open the **Settings** tab (gear icon) on the right panel.
3. At the very top, click the large default title text and change the Service Name to `spimis-backend`.
4. On the vertical menu on the right edge of the settings panel, click **Source**.
   - Find the **Add Root Directory** link (under the Source Repo box), click it, and type `/app/backend`.
5. Railway will automatically detect the `Dockerfile` inside that folder.
6. Go to the **Variables** tab (at the very top) and add the required environment variables. You can reference Railway's auto-generated variables for the databases:
   - `POSTGRES_DB` = `${{Postgres.PGDATABASE}}`
   - `POSTGRES_USER` = `${{Postgres.PGUSER}}`
   - `POSTGRES_PASSWORD` = `${{Postgres.PGPASSWORD}}`
   - `POSTGRES_HOST` = `${{Postgres.PGHOST}}`
   - `POSTGRES_PORT` = `${{Postgres.PGPORT}}`
   - `REDIS_URL` = `${{Redis.REDIS_URL}}`
   - `DJANGO_SECRET_KEY` = *(Use a securely generated string, e.g., from `python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"`)*
   - `DJANGO_DEBUG` = `False`
   - `DJANGO_ALLOWED_HOSTS` = `*` (or your specific domain)
   - `DJANGO_SETTINGS_MODULE` = `config.settings.prod`
7. Railway will automatically trigger a deployment. Wait for it to complete.
7. Once deployed, generate a public domain for the backend in the **Settings** -> **Networking** tab. Note this URL, as it will be needed for the frontend.

### 3. Deploying the Frontend (to Vercel)

> **Recommended**: To avoid hitting Railway's 3-service limit on unverified free tiers (Postgres, Redis, Backend), we highly recommend deploying the Next.js frontend to **Vercel**, which is completely free and optimized for Next.js.

1. Go to [Vercel](https://vercel.com/) and log in with your GitHub account.
2. Click **Add New...** -> **Project**.
3. Import your SPIMIS GitHub repository.
4. In the **Configure Project** step:
   - Next to **Root Directory**, click **Edit** and select the `/app/frontend` folder.
   - Expand **Environment Variables** and add:
     - Name: `NEXT_PUBLIC_API_URL`
     - Value: `https://<your-backend-railway-domain>/api`
5. Click **Deploy**. Vercel will automatically build the frontend and provide you with a live, production-ready URL!

### 4. Post-Deployment Steps (Migrations & Superuser)
Once the backend is up and running, you need to apply database migrations and create an admin user.
1. Open the **Command Palette** (Cmd/Ctrl + K) in Railway while viewing the `spimis-backend` service.
2. Select **Execute Command**.
3. Run migrations: `python manage.py migrate`
4. Create a superuser: `python manage.py createsuperuser` and follow the prompts.

Your SPIMIS instance should now be fully operational on Railway!

## 🔑 Sign-in with Keycloak (OpenID Connect)

With `OIDC_ENABLED=true`, people sign in on Keycloak instead of the Django password form. Django is the OIDC client: it runs the authorization code flow (PKCE, state, nonce) and keeps Keycloak's tokens in the same httpOnly cookies as before, so neither the browser's JavaScript nor Next.js ever handles a token. Every API request is checked against the realm's public keys (signature, issuer, audience `spimis-api`, expiry, token type).

**Keycloak decides who someone is; SPIMIS decides what they may do.** Ministries, roles and permissions stay in Django, and roles in the token are ignored. Someone without a SPIMIS account is refused, not created.

### Set up (from `app/infra`)

1. Copy `keycloak.env.example` to `keycloak.env` and choose Keycloak's administrator. In `.env`, set `OIDC_CLIENT_SECRET` (`openssl rand -hex 32`) and check the other `OIDC_*` values.
2. `docker compose --profile keycloak up -d keycloak`. The first start imports `keycloak/spimis-realm.json`; later changes to that file are **not** applied to an existing realm.
3. Copy the existing users, with their passwords and 2FA devices:

   ```bash
   docker exec --env-file keycloak.env spimis-backend-1 python manage.py keycloak_sync_users --dry-run
   docker exec --env-file keycloak.env spimis-backend-1 python manage.py keycloak_sync_users
   ```
4. Set `OIDC_ENABLED=true` and run `docker compose up -d backend worker beat`. Everyone signs in again once.

### Day to day

* **New user:** create them in SPIMIS (ministry, roles), then in Keycloak with the same e-mail address and *Email verified* on, or run `keycloak_sync_users`. They are linked at the first sign-in; after that Keycloak's id counts, not the e-mail.
* **Someone leaves:** disable them in SPIMIS (takes effect on the next request) and in Keycloak.
* **Forgotten password or lost phone:** Keycloak → Users → Credentials.
* **Two-factor authentication:** SPIMIS still decides who needs it (`MFA_REQUIRED_FOR_ADMINS`, or the user's own choice) and Keycloak asks for the code.
* **Keycloak is down:** set `OIDC_ENABLED=false` and restart the backend; Django passwords work again (as they were when the user was copied). `LOCAL_LOGIN_ENABLED=true` offers both sign-ins at once; use that only while moving over, because Keycloak's lockouts and disabled accounts do not apply to local passwords.
* **Keycloak was rebuilt:** run `keycloak_sync_users --relink`.

### Production

The compose service runs Keycloak in development mode. In production run `start` with HTTPS (`KC_HOSTNAME=https://…`) and its own PostgreSQL database (`KC_DB=postgres`), and include that database in your backups: SPIMIS's nightly backup does not cover it. Set `OIDC_ISSUER`, `OIDC_REDIRECT_URI` and `FRONTEND_URL` to the public HTTPS addresses, and keep Keycloak's admin console off the public internet.

## 💾 Backup and Recovery

A nightly job (01:30 Dili time, `BACKUP_HOUR` / `BACKUP_MINUTE`) dumps the database, copies new documents from the object store, writes a checksum manifest and checks that the result can be read back. Administrators see the history under **Administration → Backups** and are notified by e-mail when a run fails.

* **Requirements:** the Celery `worker` and `beat` services must be running, and `BACKUP_DIR` (default `/backups`) must be persistent storage mounted in both `backend` and `worker`.
* **Production:** mount separate, encrypted, off-site storage there. Backups on the same disk as the database do not survive losing that disk, and the files are not encrypted by the application.
* **Kept:** every backup from the last 24 hours, then the newest of each of the last 14 days, 8 weeks and 12 months (`BACKUP_KEEP_*`).

Run these from `app/infra`:

```bash
# List the backups on disk and whether each is intact
docker compose run --rm backend python manage.py restore_backup --list

# Recovery drill: restore into a separate database, live data untouched
docker compose run --rm backend python manage.py restore_backup NAME --into spimis_drill --create

# Real recovery: replaces the live database and puts back missing documents
docker compose stop backend worker beat
docker compose run --rm backend python manage.py restore_backup NAME --yes
docker compose up -d
```

A restore runs in one transaction: if anything fails, the database is left as it was. If a restore over a newer version of the system is refused because of tables added since, restore with `--into NEW_DATABASE --create` and point `POSTGRES_DB` at it. The database user needs permission to create databases for `--create`, and to create the PostGIS extension.

## 📄 Documentation

Authoritative specifications, product requirements, and system diagrams are located in the root folder (e.g., `SPIMIS-Unified-Spec.md`).
