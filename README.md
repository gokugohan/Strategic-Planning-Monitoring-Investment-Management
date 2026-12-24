# SPIMIS — Strategic Planning and Investment Management Information System

The **Strategic Planning and Investment Management Information System (SPIMIS)** is a comprehensive enterprise platform developed for the Ministry of Planning and Strategic Investment (MPIE) in Timor-Leste. 

**Version 1.9.1** · [what each version contains](CHANGELOG.md)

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
   Define KPIs and track quantifiable indicators linked to projects and strategic outcomes. Collect values every quarter or year, also without a connection. A second person approves them before they count.

5. **Role-Based Access Control (RBAC)**
   Enterprise-grade authorization ensuring users can only interact with data pertinent to their role (e.g., Line Ministry Planners, National Directors, Reviewers, System Administrators).

6. **Security & Auditability**
   Sign-ins, changes, downloads and exports are recorded in an audit log that the database refuses to change. Deleted records go to a Recycle Bin and can be restored. Administrators sign in with two-factor authentication.

## 🏗️ Architecture Stack

SPIMIS uses a decoupled frontend-backend architecture:

- **Frontend**: Next.js (TypeScript) providing a highly responsive, modern single-page dashboard experience. Styled with custom Bootstrap and tailored aesthetics.
- **Backend**: Python-based Django and Django Rest Framework (DRF) serving REST APIs.
- **Database**: PostgreSQL (with PostGIS for the project map).
- **Caching & Storage**: Redis for the task queue, rate limits and sign-in locks, and SeaweedFS for S3-compatible document/attachment storage (access keys required, no anonymous access).
- **Infrastructure**: Fully Dockerized for seamless local development and production deployments.

## 💻 Getting Started

All application source code resides in the `/app` directory.

Please refer to the [Application Developer Guide (`app/README.md`)](./app/README.md) for step-by-step instructions on setting up the local development environment, starting the Docker services, and seeding the database with demo data.

## 🚢 Deployment

SPIMIS runs on one government server with Docker: `app/infra/docker-compose.prod.yml` starts HTTPS, web pages, API, scheduled work, database, queue and document storage. The [operations guide](./app/docs/operations.md) covers installation, monitoring, backups, recovery, updates and security incidents.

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

| Document | For |
|---|---|
| User guide: [English](./app/frontend/public/help/user-guide.en.md), [Português](./app/frontend/public/help/user-guide.pt.md), [Tetun](./app/frontend/public/help/user-guide.tet.md) | Everyone who works with the system |
| [Administrator guide](./app/docs/administrator-guide.md) | Accounts, roles, settings, reporting periods |
| [Operations guide](./app/docs/operations.md) | The people who run the server |
| [Personal data](./app/docs/data-protection.md) | Data protection officer, security reviewers |
| [Developer guide](./app/README.md) | Developers |
| Specifications and requirements | Kept by the project team, not part of this repository |

People with an account can read the API description at `/api/schema/swagger-ui/`.
