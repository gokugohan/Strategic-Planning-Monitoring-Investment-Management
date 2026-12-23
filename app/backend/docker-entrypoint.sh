#!/bin/sh
set -e

# Compose passes an unset variable as empty text, which gunicorn cannot read.
[ -n "$WEB_CONCURRENCY" ] || unset WEB_CONCURRENCY

case "$1" in
    celery)
        # Only the web container prepares the database; the others wait for it.
        until python manage.py migrate --check >/dev/null 2>&1; do
            echo "Waiting for the database to be prepared..."
            sleep 3
        done
        ;;
    *)
        # With several web containers, set RUN_SETUP=false on all but one.
        if [ "${RUN_SETUP:-true}" = "true" ]; then
            echo "Running database migrations..."
            python manage.py migrate --noinput
            echo "Checking initial data..."
            python manage.py seed_initial
            python manage.py ensure_bucket || echo "Document storage cannot be reached; uploads will fail until it can."
        fi
        ;;
esac

exec "$@"
