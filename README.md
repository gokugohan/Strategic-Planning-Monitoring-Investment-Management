# SPIMIS — Strategic Planning and Investment Management Information System

![SPIMIS: the public results page and the staff overview](./app/docs/images/social-preview.png)

SPIMIS follows public investment from national goals to projects, budgets and results, with Timor-Leste as the example. Staff plan, approve and monitor; everyone else can read the published results without an account.

> **This is not an official system of the ministry.** It is a personal project, built to understand SPIMIS. It is modelled on the work of the Ministry of Planning and Strategic Investment (MPIE) of Timor-Leste.

**Version 1.9.2** · [what each version contains](CHANGELOG.md)

## What it does

| | |
|---|---|
| **Public site** | Indicators by topic with their latest value, target, history and source; approved projects; downloads as CSV and JSON |
| **Planning** | Goals, outcomes and objectives, linked to the Strategic Development Plan, the Sustainable Development Goals and other frameworks; indicators with yearly targets |
| **Proposals** | Draft → submitted → technical review → financial review → final approval, with revision or rejection on the way. Nobody approves their own proposal |
| **Budget** | Ceilings for each ministry, allocations, commitments and expenditure, by year and funding source |
| **Projects** | Stage, milestones, physical and financial progress, documents, and a map |
| **Monitoring** | Values entered each period, also without a connection; they count once a second person has approved them |
| **Reports** | PDF and Excel, a report builder, a report for donors, and the comparison of two years |
| **Administration** | Roles and permissions, reporting periods, audit log, recycle bin, backups and system health |

All pages, notifications and e-mails are in **English, Portuguese and Tetum**. The site works on phones and in dark mode.

## Where the figures come from

An administrator can load, and remove again, a set of published figures for Timor-Leste: 17 indicators with 148 values, budgets and spending of institutions, and 13 contracts. They come from 14 publications, among them the General State Accounts, budget execution reports, the 2022 census and the World Development Indicators. Every figure names its publication and the page or table. The set was collected for this project, not supplied by those institutions, so check the original before quoting a figure.

## Security

- Passwords with two-factor sign-in, which administrators, approvers, national planners and auditors must use in production
- Permissions for each role, limited to a person's own ministry where that applies
- An audit log that the database refuses to change
- Private documents, checked when uploaded and downloaded only through the application

No independent security test has been done yet. See [security](./app/docs/security.md).

## Built with

Next.js and TypeScript with Bootstrap · Django and Django REST Framework · PostgreSQL with PostGIS · Redis and Celery · SeaweedFS (S3) for documents · Docker

## Getting started

All application source code resides in the `/app` directory.

Please refer to the [Application Developer Guide (`app/README.md`)](./app/README.md) for step-by-step instructions on setting up the local development environment, starting the Docker services, and seeding the database with demo data.

## Deployment

SPIMIS runs on one server with Docker: `app/infra/docker-compose.prod.yml` starts HTTPS, web pages, API, scheduled work, database, queue and document storage. The [operations guide](./app/docs/operations.md) covers installation, monitoring, backups, recovery, updates and security incidents.

## Backup and recovery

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

## Documentation

| Document | For |
|---|---|
| User guide: [English](./app/frontend/public/help/user-guide.en.md), [Português](./app/frontend/public/help/user-guide.pt.md), [Tetun](./app/frontend/public/help/user-guide.tet.md) | Everyone who works with the system |
| [Administrator guide](./app/docs/administrator-guide.md) | Accounts, roles, settings, reporting periods |
| [Operations guide](./app/docs/operations.md) | The people who run the server |
| [Security](./app/docs/security.md) | Security reviewers |
| [Personal data](./app/docs/data-protection.md) | Data protection officer, security reviewers |
| [Developer guide](./app/README.md) | Developers |
| Specifications and requirements | Kept by the project team, not part of this repository |

People with an account can read the API description at `/api/schema/swagger-ui/`.

## License

Copyright © 2026 Helder Chebre

The code of SPIMIS is free software under the [GNU Affero General Public License, version 3](./LICENSE) (AGPL-3.0-only). You may use, study, change and share it. If you share a changed version, or let others use one over a network, you must give them its source code under the same license. There is no warranty.

Not covered by this license:

- the logo and the photo on the sign-in page (`logo.png`, `icon.svg` and `login-photo.jpg` in `app/frontend/public`, and the picture in `app/docs/images`): all rights reserved
- the published figures, which belong to the institutions named as their sources
