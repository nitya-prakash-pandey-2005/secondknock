#!/usr/bin/env bash
# Starts compose.demo.yaml as a visitor does, checks it, and removes it again. CI runs this.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
export COMPOSE_PROJECT_NAME=sk-demo-test HTTP_PORT=127.0.0.1:18090 HTTPS_PORT=127.0.0.1:18453
site=http://localhost:18090
demo=(docker compose -f compose.demo.yaml)

clean_up() { "${demo[@]}" down --volumes --timeout 5 > /dev/null 2>&1 || true; }
trap clean_up EXIT
fail() {
  echo "FAILED: $1" >&2
  "${demo[@]}" logs --tail 40 >&2 || true
  exit 1
}
status() { curl --silent --max-time 10 --output /dev/null --write-out '%{http_code}' "$@"; }
login() {
  status -H 'Content-Type: application/json' -d "{\"login\":\"$1\",\"password\":\"$2\"}" "$site/api/auth/login"
}

"${demo[@]}" up --build --quiet-pull --detach --wait --wait-timeout 300 || fail "it does not start"
[ "$(status "$site/")" = 200 ] || fail "the website does not answer"
[ "$(login agent second-knock-desk)" = 200 ] || fail "the login agent of the README is refused"
[ "$(login admin second-knock-admin)" = 200 ] || fail "the login admin of the README is refused"
[ "$(login agent something-else-here)" = 401 ] || fail "a wrong password is accepted"
echo "ok: the website and both logins of the README"

# The same five customers as after a release, but at our own courier. It loses answers.
"${demo[@]}" exec -T api python - < deploy/live-check.py || fail "a customer was not served right"
echo "ok: five customers and the courier's list"
