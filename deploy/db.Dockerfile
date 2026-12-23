# Postgres plus the two files that make our roles and database when the volume is new.
FROM postgres:18-alpine@sha256:8b91ad9fee480dd9c050dd82285299bd6922db2a7cf19afb00fdb936ec561ce5
COPY deploy/db/01-roles.sql deploy/db/02-database.sql /docker-entrypoint-initdb.d/
USER postgres
