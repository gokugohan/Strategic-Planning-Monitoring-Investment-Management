# SPIMIS operations guide

For the people who install and look after SPIMIS on the government server.
All commands run in `app/infra`. To keep them short, this guide writes `dc` for:

```bash
alias dc='docker compose -f docker-compose.prod.yml --env-file .env.prod'
```

## 1. What runs where

| Service | Task | Reachable from outside |
|---|---|---|
| `caddy` | HTTPS; sends requests to the web pages or the API | Yes, ports 80 and 443 |
| `frontend` | Web pages (Next.js) | No |
| `backend` | API and `/console/` (Django) | No |
| `worker`, `beat` | E-mails, reminders, backups and other scheduled work | No |
| `db` | PostgreSQL with PostGIS | No |
| `redis` | Queue, rate limits and sign-in locks | No |
| `seaweedfs` | Documents and pictures | No |
| `clamav` | Virus check of uploads (about 2 GB of memory) | No |

`caddy` and `frontend` are on a network of their own and cannot reach the database, the
queue or the documents; only `backend` is on both.

Starting point for a server: 4 processor cores, 16 GB of memory and 200 GB of
encrypted disk, running a supported 64-bit Linux with Docker Engine and the
Compose plugin. The size needed for the expected number of users must be
confirmed with a load test on the real server.

Open only ports 80 and 443 to users, and SSH only to the administrators' network.
The server must reach the mail server, and the internet for operating-system and
image updates.

## 2. First installation

1. Copy the released source to the server and go to `app/infra`.
2. `cp .env.prod.example .env.prod && chmod 600 .env.prod`, then fill it in. The
   file explains every value. Use a new random value for each secret. The backend
   refuses to start with the example values.
3. Choose the certificate with `SPIMIS_TLS`: empty for an automatic one (the
   server must be reachable from the internet), or your own files in `certs/`.
4. Set `BACKUP_PATH` to storage on **another** machine, encrypted, writable by
   user id 10001.
5. Build and start:

   ```bash
   dc build
   dc up -d
   dc ps            # backend must become "healthy"
   ```

   The first start creates the tables, the roles, the ministries and
   municipalities, the approval workflow and the first administrator. It creates
   no demo accounts.
6. Sign in as the first administrator, change the password and set up two-factor
   authentication. Approvers, national planners and auditors must use it as well: they set
   it up at their first sign-in and need an authenticator app (`MFA_REQUIRED_ROLES`).
   Then empty `DJANGO_SUPERUSER_EMAIL` and
   `DJANGO_SUPERUSER_PASSWORD` in `.env.prod` and run `dc up -d`.
7. Open **Administration → System health**. Every line must be good, including
   mail and scheduled work (allow five minutes).
8. Make a first backup (section 4) and do a recovery drill (section 5) **before**
   real data is entered.

Never set `SPIMIS_ENABLE_DEMO_DATA` on this server. Without it the commands that
create demo accounts and data refuse to run.

## 3. Watching the system

- `https://ADDRESS/api/health/` answers 200 when the database, queue, storage and
  migrations are good and 503 when not. Point the monitoring tool here and
  alert after three failures.
- **Administration → System health** adds mail, scheduled work and the age of the
  last backup. It does not watch the disks: let the monitoring tool alert at 80%.
- `ERROR_EMAILS` receives a message for each server error.
- Logs are one JSON object per line: `dc logs -f backend`. Every answer carries an
  `X-Request-ID`; ask the user for it, then search: `dc logs backend | grep ID`.
- Docker keeps 10 files of 20 MB per service. Send the logs to the government's
  log server if they must be kept longer. The audit log is in the database and is
  not affected.

## 4. Backups

Every night at 01:30 (Dili) the worker saves the database and new documents to
`BACKUP_PATH`, writes checksums and checks that the result can be read back.
Administrators get a notification and an e-mail when it fails. It keeps the last 14
days, 8 weeks and 12 months; change this with `BACKUP_KEEP_*`.

```bash
dc exec worker python manage.py backup_now                   # now
dc run --rm backend python manage.py restore_backup --list   # list and check
```

The application does not encrypt backup files: the storage must do it. Keep
`.env.prod` in the institution's password safe, not next to the backups.

At most one day of work can be lost. If that is too much, turn on continuous
archiving (point-in-time recovery) on the database server as well.

## 5. Recovery

**Drill, every three months.** Live data is not touched. Record the date, the
backup used and the time taken.

```bash
dc run --rm backend python manage.py restore_backup NAME --into spimis_drill --create
dc exec db sh -c 'dropdb -U "$POSTGRES_USER" spimis_drill'
```

**Real recovery.** This replaces the live database.

```bash
dc stop backend worker beat
dc run --rm backend python manage.py restore_backup NAME --yes
dc up -d
```

The restore runs in one transaction, so a failure leaves the database as it was.
It also puts back missing documents. `--skip-documents` restores the database only.

**New server.** Install Docker, copy the source of the same version, `.env.prod`
and the backup folder, run `dc up -d`, then do a real recovery.

## 6. Updating

1. Read the release notes and tell the users.
2. Make a backup (`backup_now`) and check it with `restore_backup --list`.
3. Turn on maintenance mode in **Administration → System Settings**. Only administrators
   can then work.
4. Get the new source, raise `SPIMIS_VERSION` in `.env.prod`, then `dc build` and
   `dc up -d`. Database changes are applied at the start.
5. Check System health, sign in, open a proposal and a document. Turn maintenance
   mode off.

**Going back.** Set the former `SPIMIS_VERSION` and run `dc up -d`; the former
images are still on the server. If the update changed the database in a way the
former version cannot read, also restore the backup of step 2.

**Publishing a version** (developers). Raise the number in `CHANGELOG.md`, `README.md`,
`app/frontend/package.json`, `app/backend/config/settings/base.py` and
`app/infra/.env.prod.example`; `npm install` renews the lock file. The checks refuse different
numbers. Then `git tag -a v1.2.3 -m "SPIMIS 1.2.3"` and `git push origin v1.2.3`.

Install security updates of the operating system monthly, and rebuild with
`dc build --pull` to renew the base images.

## 7. Changing secrets

Change a secret when someone who knew it leaves, or when it may have leaked.

| Secret | How |
|---|---|
| `DJANGO_SECRET_KEY` | Move the former value to `DJANGO_SECRET_KEY_FALLBACKS`, set a new one, `dc up -d`. Everyone must sign in again. Without the former value, people with two-factor authentication need a recovery code or a reset. |
| `POSTGRES_PASSWORD` | `dc exec db psql -U spimis -c "\password spimis"`, then the same value in `.env.prod` and `dc up -d` |
| `REDIS_PASSWORD`, `S3_ACCESS_KEY`, `S3_SECRET_KEY`, mail | New value, `dc up -d` |

## 8. When something is wrong

| Sign | Check |
|---|---|
| Page does not open | `dc ps`, `dc logs caddy`; certificate, DNS and firewall |
| 503 from `/api/health/` | The answer names the part that fails; look at its log |
| 503 "maintenance" | Maintenance mode is on in System Settings |
| Every upload is refused | `dc logs clamav`; after the installation it first loads its virus list for some minutes |
| People must sign in again after a pause | Intended: office accounts after 2 hours without use or 12 hours in total (`OFFICE_IDLE_MINUTES`, `OFFICE_SESSION_HOURS`) |
| No e-mails | System health, `dc logs worker`, mail settings |
| No reminders or backups | `dc logs beat`, `dc logs worker` |
| Someone cannot sign in | Five failures lock the account for 15 minutes. Reset the password or the two-step sign-in on the Users page |
| Everyone in one office is refused sign-in | Many failures from one address; see the limits in `../README.md` |
| Disk is full | Old images (`docker image prune`), backups on the wrong disk |

## 9. Security incident

1. **Contain.** Deactivate the account on the Users page (it ends its sessions at
   once), or run `dc stop caddy` to close the system to everyone.
2. **Keep the evidence.** Before restarting anything: `dc logs > incident.log`,
   export the audit log for the period, make a backup and label it.
3. **Assess.** The audit log shows sign-ins, changes, downloads and exports, with
   the person and address. Establish which records and people are affected.
4. **Report** to the head of the institution, TIC Timor and the people affected, as
   the law and the institution's policy require.
5. **Recover.** Change the secrets of section 7, restore if data was altered, update.
6. **Learn.** Write down the cause and what will change.

## 10. Calendar

| When | What |
|---|---|
| Daily | System health; last night's backup |
| Monthly | System updates; disk space; list of administrators |
| Every three months | Recovery drill; review of users and roles; inactive accounts |
| Yearly | Independent security test; review of this guide; renewal of certificates that are not automatic |

## 11. SPIMIS on Railway

Railway (railway.com) is a hosting company; the servers are in Singapore. This
installation is for showing and trying the system. Before real government data goes
there, the ministry must agree that a foreign company may hold it.

| Service | Made from | Notes |
|---|---|---|
| `web` | `infra/railway/caddy` | The only public address |
| `frontend` | `frontend` | Internal; port 3000 |
| `backend` | `backend` | Internal; port 8000; holds the settings the next two refer to |
| `worker` | `backend` | Volume `/backups`; start command below |
| `beat` | `backend` | Start command below |
| `db` | `infra/railway/db` | PostgreSQL with PostGIS; volume `/var/lib/postgresql` |
| `redis` | image `redis:7-alpine` | Volume `/data` |
| `documents` | Railway bucket | Private file storage; `S3_REGION=auto`, `S3_ADDRESSING_STYLE=virtual` |

- **Start commands.** `worker` (with `RAILWAY_RUN_UID=0`; it takes over the volume, then
  gives up administrator rights):
  `/bin/sh -c "chown -R 10001:10001 /backups && export HOME=/tmp && exec setpriv --reuid=10001 --regid=10001 --clear-groups /docker-entrypoint.sh celery -A config worker -l info --concurrency 2"`.
  `beat`: `/docker-entrypoint.sh celery -A config beat -l info --pidfile= --schedule /tmp/celerybeat-schedule`.
- **Updating.** Export the released version, so that no local files go along, and upload
  each folder: `git archive v1.9.1 app | tar x -C /tmp/spimis`, then
  `railway up /tmp/spimis/app/backend --path-as-root --service backend`, and the same for
  `worker`, `beat`, `frontend` and `web`. Make a backup first.
- **A new address.** Change `DJANGO_ALLOWED_HOSTS` and `CORS_ALLOWED_ORIGINS` of
  `backend`, and `NEXT_PUBLIC_API_URL` of `frontend`, which must then be built again.
- **Search engines** are told not to list the site. To allow it, set `ROBOTS=all` on `web`.

Not yet as section 2 asks: there is no virus check (`clamav`), no mail server
(`EMAIL_BACKEND` is the `dummy` one, so no e-mail is sent), and the backups are in the same
Railway account as the database.
