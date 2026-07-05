#!/bin/sh
set -e

echo "Running database migrations..."
python manage.py migrate --noinput

echo "Seeding roles..."
python manage.py seed_roles 2>/dev/null || true

echo "Creating superuser if needed..."
python manage.py create_initial_superuser 2>/dev/null || true

echo "Starting server..."
exec "$@"
