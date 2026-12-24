#!/bin/sh
# A new key at every start; it never leaves this container.
set -e
mkdir -p /etc/postgres-tls
openssl req -new -x509 -days 3650 -nodes -subj "/CN=spimis-db" \
    -out /etc/postgres-tls/server.crt -keyout /etc/postgres-tls/server.key 2>/dev/null
chown -R postgres:postgres /etc/postgres-tls
chmod 600 /etc/postgres-tls/server.key
exec docker-entrypoint.sh postgres -c ssl=on \
    -c ssl_cert_file=/etc/postgres-tls/server.crt \
    -c ssl_key_file=/etc/postgres-tls/server.key
