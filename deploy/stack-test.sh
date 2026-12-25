#!/usr/bin/env bash
# Releases the last commit on this machine with throwaway values, the same way as on the
# server, checks it, and removes it again. CI runs this. It needs Linux and Docker.
set -euo pipefail
repo=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd -P)
work=$(mktemp -d)
export COMPOSE_PROJECT_NAME=sk-stack-test
export HTTP_PORT=127.0.0.1:18080 HTTPS_PORT=127.0.0.1:18443
export SETTINGS_FILE=$work/settings BASE_DIR=$work BACKUP_DIR=$work/backups
site=http://localhost:18080
commit=$(git -C "$repo" rev-parse HEAD)
release=$work/releases/$commit

stack() { "$release/deploy/stack.sh" "$@"; }
clean_up() {
  stack down --volumes --timeout 5 > /dev/null 2>&1 || true
  rm -rf "$work"
}
trap clean_up EXIT

fail() {
  echo "FAILED: $1" >&2
  stack logs --tail 40 >&2 || true
  exit 1
}
passed() { echo "ok: $1"; }
same() { [ "$2" = "$3" ] || fail "$1: expected '$2', got '$3'"; }

headers() { curl --silent --max-time 10 --output /dev/null --dump-header - "$@" | tr -d '\r'; }
header() { sed -n "s/^$1: //Ip"; }
# As the app role, over the network, so with its password.
as_app() {
  # shellcheck disable=SC2016 # the container fills in the password
  stack exec -T db sh -c 'PGPASSWORD=$DB_APP_PASSWORD exec psql -h db -U secondknock_app \
    -d secondknock --quiet -v ON_ERROR_STOP=1 -c "$1"' sh "$1" < /dev/null 2>&1
}
# Everything in the database: tables, rows and permissions. Two lines are random each time.
contents() {
  stack exec -T db pg_dump -U postgres secondknock < /dev/null | grep -v '^\\\(un\)\?restrict '
}

mkdir -p "$release"
git -C "$repo" archive "$commit" | tar -x -C "$release"
bash "$repo/deploy/server-setup.sh" settings "$SETTINGS_FILE"

if "$release/deploy/stack.sh" ps > /dev/null 2>&1; then fail "it accepts an empty SITE_ADDRESS"; fi
sed -i 's|^SITE_ADDRESS=.*|SITE_ADDRESS=http://localhost|' "$SETTINGS_FILE"
cp "$SETTINGS_FILE" "$work/good"
for bad in "" short "$(printf 'k%.0s' {1..31})"; do
  sed -i "s|^SECRET_KEY=.*|SECRET_KEY=$bad|" "$SETTINGS_FILE"
  if "$release/deploy/activate.sh" > /dev/null 2>&1; then fail "it starts with SECRET_KEY '$bad'"; fi
done
cp "$work/good" "$SETTINGS_FILE"
passed "an empty or short secret stops the release"

"$release/deploy/activate.sh"
passed "/readyz answers through the proxy"

# The worker has no address to ask, so Docker's health check has to say it.
check_worker() {
  stack up -d --no-deps --wait --wait-timeout 60 worker || fail "the worker is not healthy"
}
check_worker
logs=$(stack logs --no-color worker 2>&1)
grep -q '"event": "worker_started"' <<< "$logs" || fail "the worker has not started"
if grep -q '"level": "\(ERROR\|CRITICAL\)"' <<< "$logs"; then fail "the worker logs an error"; fi
passed "the worker is up and healthy"

guest=$(curl -s -o /dev/null -w '%{http_code}' -X POST "$site/api/auth/guest")
same "a guest who looks around" 200 "$guest"
passed "the release has set up the demo"

# Read here without the tool that builds the image, so that a mistake there shows up.
policy=$(sed -n 's/^  "\(.*\)",$/\1/p' "$repo/frontend/security-headers.ts" | paste -sd '|' | sed 's/|/; /g')
[ -n "$policy" ] || fail "no policy found in security-headers.ts"
check_headers() {
  local answer
  answer=$(headers "$site$1")
  same "status of $1" "$2" "$(head -n 1 <<< "$answer" | cut -d ' ' -f 2)"
  same "policy of $1" "$policy" "$(header content-security-policy <<< "$answer")"
  same "nosniff of $1" nosniff "$(header x-content-type-options <<< "$answer")"
  same "referrer policy of $1" no-referrer "$(header referrer-policy <<< "$answer")"
  same "HSTS of $1" max-age=31536000 "$(header strict-transport-security <<< "$answer")"
}
check_headers / 200
check_headers /readyz 200
check_headers /api/unknown 404
check_headers /assets/missing.js 404
passed "every answer has the policy from security-headers.ts"

same "an unknown path" "$(curl -s "$site/")" "$(curl -s "$site/some/page")"
asset=$(curl -s "$site/" | grep -o '/assets/[^"]*\.js' | head -n 1)
same "cache of a hashed file" "public, max-age=31536000, immutable" \
  "$(headers "$site$asset" | header cache-control)"
same "cache of a missing file" "" "$(headers "$site/assets/missing.js" | header cache-control)"
same "cache of an API answer" no-store "$(headers "$site/api/unknown" | header cache-control)"
same "the build manifest is private" "$(curl -s "$site/")" "$(curl -s "$site/.vite/manifest.json")"
same "the picture for shared links, with its whole address" http://localhost/social.png \
  "$(curl -s "$site/" | grep -o 'http://[^"]*/social\.png')"
same "that picture" image/png "$(headers "$site/social.png" | header content-type)"
passed "pages and caching"

# The API counts wrong passwords by address, and only the proxy knows the real one. If that
# broke, either a forged header would beat the limit, or one visitor would lock out everybody.
try_password() {
  curl -s -o /dev/null -w '%{http_code}' -H 'Content-Type: application/json' \
    -H "X-Forwarded-For: 198.51.100.$1" -H "Forwarded: for=198.51.100.$1" \
    -d "{\"login\":\"nobody-$1\",\"password\":\"wrong\"}" "$site/api/auth/login"
}
for number in {1..20}; do same "wrong password $number" 401 "$(try_password "$number")"; done
same "one more, with another forged address" 429 "$(try_password 21)"
# The container of the API as a second visitor, with an address of its own.
second=$(stack exec -T api python - << 'PYTHON'
import http.client
visitor = http.client.HTTPConnection("proxy", 8080, timeout=10)
visitor.request("POST", "/api/auth/login", '{"login":"somebody","password":"wrong"}',
                {"Host": "localhost", "Content-Type": "application/json"})
print(visitor.getresponse().status)
PYTHON
)
same "a second visitor" 401 "$second"
passed "the login limit counts real addresses"

public=$(docker ps --filter "label=com.docker.compose.project=$COMPOSE_PROJECT_NAME" \
  --format '{{.Label "com.docker.compose.service"}} {{.Ports}}' | grep -e '->' | cut -d ' ' -f 1)
same "services with public ports" proxy "$public"
passed "only the proxy has public ports"

as_app "INSERT INTO tenants (id, kind, opt_out_scope) VALUES (md5('t')::uuid, 'demo', 'shipment')" ||
  fail "the app role cannot write"
as_app "INSERT INTO shipments (id, tenant_id, awb, status, read_at)
  VALUES (md5('s')::uuid, md5('t')::uuid, 'TEST1001', 'ndr', now())"
as_app "INSERT INTO timeline_events (id, tenant_id, shipment_id, actor, kind)
  VALUES (md5('e')::uuid, md5('t')::uuid, md5('s')::uuid, 'bot', 'contacted')"
check_app_role() {
  local statement answer
  for statement in \
    "UPDATE timeline_events SET kind = 'changed'" \
    "DELETE FROM timeline_events" \
    "TRUNCATE timeline_events" \
    "DROP TRIGGER timeline_events_append_only ON timeline_events" \
    "ALTER TABLE shipments ADD COLUMN extra text" \
    "CREATE TABLE extra (id int)"; do
    if answer=$(as_app "$statement"); then fail "the app role may: $statement"; fi
    grep -q 'permission denied\|must be owner' <<< "$answer" || fail "$statement: $answer"
  done
}
check_app_role
passed "the app role cannot change the tables or the timeline"

# The marker stands for an address. Postgres shows it to the app, but no log may hold it.
marker=MARKER-7f3a
for statement in \
  "INSERT INTO tenants (id, kind, opt_out_scope, name) VALUES (gen_random_uuid(), 'x', 'shipment', '$marker')" \
  "SELECT 1 FRM x '$marker'" \
  "SELECT '$marker'::int"; do
  if answer=$(as_app "$statement"); then fail "Postgres accepts: $statement"; fi
  grep -q "$marker" <<< "$answer" || fail "this proves nothing, the error has no marker: $answer"
done
# A conversation ID in an address, once with an answer and once without an API.
curl -s -o /dev/null "$site/api/chat/$marker/messages?key=$marker"
stack stop api
check_headers "/api/chat/$marker" 502
stack start api
stack ready
logs=$(stack logs --no-color 2>&1)
[ -n "$logs" ] || fail "there are no logs to check"
if grep -q "$marker" <<< "$logs"; then fail "a log holds the marker"; fi
while IFS='=' read -r name value; do
  if grep -qF "$value" <<< "$logs"; then fail "a log holds the value of $name"; fi
done < <(grep '^SECRET_KEY=\|_PASSWORD=' "$SETTINGS_FILE")
passed "no log holds a row, a statement, an address or a secret"

before=$(contents)
stack restart
stack ready
check_worker
same "contents after a restart" "$before" "$(contents)"
passed "a restart keeps the data"

"$release/deploy/backup.sh"
stack down --volumes
if docker volume inspect "${COMPOSE_PROJECT_NAME}_database" > /dev/null 2>&1; then
  fail "the database volume is still there"
fi
# The release made a copy too, before there were any rows.
copies=("$BACKUP_DIR"/*.dump)
"$release/deploy/restore.sh" "${copies[-1]}" --yes || fail "restore"
same "contents after a restore" "$before" "$(contents)"
check_app_role
passed "a lost database comes back from the backup"
