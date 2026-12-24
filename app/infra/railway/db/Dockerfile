# PostgreSQL with PostGIS and encrypted connections: the backend refuses an
# unencrypted connection to a database on another host.
FROM postgis/postgis:18-3.6
COPY start.sh /usr/local/bin/start.sh
RUN chmod 755 /usr/local/bin/start.sh
ENTRYPOINT ["/usr/local/bin/start.sh"]
