#!/usr/bin/env bash
# Puts the database back to a saved copy. Everything written after that copy goes away.
#   sudo /opt/secondknock/current/deploy/restore.sh /var/backups/secondknock/<file>.dump
# The replaced database is kept as "secondknock_replaced" until the next restore.
set -euo pipefail
stack=$(dirname "${BASH_SOURCE[0]}")/stack.sh
base=${BASE_DIR:-/opt/secondknock}
file=${1:?name the .dump file to restore}

stop() {
  echo "restore: $1" >&2
  exit 1
}
sql() { "$stack" exec -T db psql -U postgres --quiet --set ON_ERROR_STOP=1 "$@"; }

[ -r "$file" ] || stop "cannot read $file"
if [ "${2:-}" != --yes ]; then
  read -r -p "Replace the live database with $(basename "$file")? Type yes: " answer || true
  [ "${answer:-}" = yes ] || stop "nothing changed"
fi
exec 9> "$base/lock"
flock -n 9 || stop "a release or another restore is running"

"$stack" up -d --wait db
# First into a new database: a damaged file then cannot harm the live one.
sql -c 'DROP DATABASE IF EXISTS secondknock_new WITH (FORCE)' < /dev/null
sql --set database=secondknock_new -f /docker-entrypoint-initdb.d/02-database.sql < /dev/null
"$stack" exec -T db pg_restore -U postgres --exit-on-error -d secondknock_new < "$file" ||
  stop "the copy could not be read. The live database is unchanged."

mapfile -t services < <("$stack" config --services | grep -vx -e db -e migrate)
"$stack" stop "${services[@]}"
sql << 'SQL'
DROP DATABASE IF EXISTS secondknock_replaced WITH (FORCE);
BEGIN;
ALTER DATABASE secondknock RENAME TO secondknock_replaced;
ALTER DATABASE secondknock_new RENAME TO secondknock;
COMMIT;
SQL
# The copy may be older than the running code. After a rollback it can also be newer: then this
# step fails, but the older code still works on it. "ready" below decides.
"$stack" migrate || echo "restore: the tables stay as they are in the copy" >&2
"$stack" up -d --no-deps "${services[@]}"
"$stack" ready
echo "restore: done"
