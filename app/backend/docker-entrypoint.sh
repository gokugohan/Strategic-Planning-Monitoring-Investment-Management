#!/bin/sh
set -e

echo "Running database migrations..."
python manage.py migrate --noinput

echo "Seeding initial data (roles, settings, superuser)..."
python manage.py seed_initial

echo "Starting server..."
exec "$@"
