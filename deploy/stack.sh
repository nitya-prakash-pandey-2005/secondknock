#!/usr/bin/env bash
# Runs docker compose for the production stack, after checking the settings file.
#   sudo deploy/stack.sh ps
#   sudo deploy/stack.sh logs --tail 50 api
#   sudo deploy/stack.sh ready          waits until the app answers through the proxy
#   sudo deploy/stack.sh migrate        updates the tables and waits for the result
# Do not run "config" with it: that prints the secrets.
set -euo pipefail
root=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd -P)
settings=${SETTINGS_FILE:-/etc/secondknock/settings}

stop() {
  echo "stack: $1" >&2
  exit 1
}
value() { sed -n "s/^$1=//p" "$settings" | tail -n 1; }

[ -r "$settings" ] || stop "cannot read $settings. Use sudo, and see docs/deploy.md."
# Git Bash on Windows does not know Linux file permissions.
if [ "$OSTYPE" != msys ] && [ -n "$(find "$settings" -perm /077)" ]; then
  stop "other users can read $settings. Run: sudo chmod 600 $settings"
fi
for name in SECRET_KEY DB_OWNER_PASSWORD DB_APP_PASSWORD; do
  [[ $(value "$name") =~ ^[A-Za-z0-9]{32,}$ ]] ||
    stop "$name in $settings must be at least 32 letters and digits, without quotes"
done
[ "$(value DB_OWNER_PASSWORD)" != "$(value DB_APP_PASSWORD)" ] ||
  stop "the two database passwords must differ"
for name in SITE_ADDRESS TMS_BASE_URL; do
  [ -n "$(value "$name")" ] || stop "$name in $settings is empty"
done

# A variable in the shell would win over the checked file.
while read -r name; do unset "$name"; done < <(sed -n 's/^\([A-Z_]*\)=.*/\1/p' "$settings")
# A release is unpacked in a directory named after its commit.
RELEASE=${RELEASE:-$(basename "$root")}
export RELEASE
compose=(docker compose --env-file "$settings" -f "$root/deploy/compose.yaml")

case ${1:-} in
  migrate)
    # Not "run --rm": Compose refuses to start the API again when this container is gone.
    "${compose[@]}" up -d --no-deps --force-recreate migrate
    [ "$(docker wait "$("${compose[@]}" ps -aq migrate)")" = 0 ] && exit 0
    "${compose[@]}" logs migrate >&2
    stop "the migration failed"
    ;;
  ready) ;;
  *) exec "${compose[@]}" "$@" ;;
esac

address=$(value SITE_ADDRESS)
case $address in
  http://*) port=8080 ;;
  *) port=8443 address=https://$address ;;
esac
published=$("${compose[@]}" port proxy "$port" | sed -n 1p)
while [ "$SECONDS" -lt 120 ]; do
  # The real name, but always this machine: the name may not point here yet.
  if curl --silent --fail --max-time 5 --output /dev/null \
    --connect-to "::127.0.0.1:${published##*:}" "$address/readyz"; then
    exit 0
  fi
  sleep 2
done
stop "$address/readyz did not answer in time"
