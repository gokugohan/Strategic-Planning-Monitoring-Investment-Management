# SPIMIS — Application Monorepo

Strategic Planning, Monitoring & Investment Management Information System for the
Ministry of Planning and Strategic Investment (MPIE), Timor-Leste.

This folder contains the application code. Requirements and the authoritative spec
live one level up (`../SPIMIS-Unified-Spec.md`).

## Layout

| Path | What |
|---|---|
| `backend/` | Django + DRF API (Python 3.12, runs in Docker) |
| `frontend/` | Next.js (TypeScript) dashboard (Node 24, runs locally) |
| `infra/` | `docker-compose.yml` + env templates (Postgres/PostGIS, Redis, MinIO, backend) |

## Quick start

```bash
# 1. Backend + infra (from app/infra)
cp .env.example .env
docker compose up -d --build
docker compose exec backend python manage.py migrate
docker compose exec backend python manage.py seed_roles
docker compose exec backend python manage.py seed_org
docker compose exec backend python manage.py seed_demo   # creates demo admin

# API:        http://localhost:8001/api/health/
# Swagger UI:  http://localhost:8001/api/schema/swagger-ui/
# Django admin: http://localhost:8001/admin/
# MinIO console: http://localhost:9001
# (backend is mapped to host port 8001 because 8000 is often taken)

# 2. Frontend (from app/frontend)
cp .env.local.example .env.local
npm install
npm run dev
# App: http://localhost:3000
```

Demo admin credentials are printed by `seed_demo`.

## Status

Phase 1, Iteration 1 — foundation + Strategic Planning vertical slice.
See `../SPIMIS-Unified-Spec.md` §15 for the full roadmap.
