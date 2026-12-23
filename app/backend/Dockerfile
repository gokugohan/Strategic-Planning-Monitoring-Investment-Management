# Targets: "prod" (default) runs as an unprivileged user without build or test
# tools; "dev" adds the test tools and is used by infra/docker-compose.yml.
FROM python:3.12-slim AS base

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

# GDAL for the project map, DejaVu fonts for PDF reports, and the PostgreSQL 18
# client (pg_dump, pg_restore) for backups; a newer client also dumps older
# servers. The client comes from the PostgreSQL project's apt repository.
RUN apt-get update && apt-get install -y --no-install-recommends \
        gdal-bin fonts-dejavu-core postgresql-common ca-certificates \
    && /usr/share/postgresql-common/pgdg/apt.postgresql.org.sh -y \
    && apt-get install -y --no-install-recommends postgresql-client-18 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt .
RUN pip install --upgrade pip==26.3.1 && pip install -r requirements.txt
COPY docker-entrypoint.sh /docker-entrypoint.sh
RUN chmod 755 /docker-entrypoint.sh
EXPOSE 8000
ENTRYPOINT ["/docker-entrypoint.sh"]


FROM base AS dev
COPY requirements-dev.txt .
RUN pip install -r requirements-dev.txt
COPY . .
CMD ["python", "manage.py", "runserver", "0.0.0.0:8000"]


FROM base AS prod
ENV DJANGO_SETTINGS_MODULE=config.settings.prod
COPY . .
RUN DJANGO_SECRET_KEY=only-for-collectstatic python manage.py collectstatic --noinput
RUN useradd --system --uid 10001 --no-create-home spimis \
    && mkdir -p /backups && chown spimis /backups
USER spimis
HEALTHCHECK --interval=30s --timeout=5s --start-period=60s CMD \
    ["python", "-c", "import urllib.request as u; u.urlopen(u.Request('http://127.0.0.1:8000/api/health/', headers={'X-Forwarded-Proto': 'https'}), timeout=4)"]
CMD ["gunicorn", "config.wsgi:application", "-c", "gunicorn.conf.py"]
