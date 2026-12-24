#!/usr/bin/env bash
# Runs on the server as root. release.sh starts it.
#   activate.sh             builds and starts the release this file belongs to
#   activate.sh rollback    starts the previous release again, on the same database
set -euo pipefail
base=${BASE_DIR:-/opt/secondknock}
release=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd -P)

stop() {
  echo "release: $1" >&2
  exit 1
}

# Everything that keeps running, so not the database and not the one-time migration.
start() {
  local services
  mapfile -t services < <("$1/deploy/stack.sh" config --services | grep -vx -e db -e migrate)
  [ "${#services[@]}" -gt 0 ] &&
    "$1/deploy/stack.sh" up -d --no-deps --wait --wait-timeout 150 "${services[@]}" &&
    "$1/deploy/stack.sh" ready
}

exec 9> "$base/lock"
flock -n 9 || stop "another release or restore is running"
current=$(readlink "$base/current" || true)
previous=$(readlink "$base/previous" || true)

if [ "${1:-}" = rollback ]; then
  [ -n "$previous" ] || stop "there is no previous release"
  start "$previous" || stop "the previous release does not answer; see docs/deploy.md"
  ln -sfn "$previous" "$base/current"
  ln -sfn "$current" "$base/previous"
  echo "release: running $(basename "$previous") again"
  exit 0
fi

stack=$release/deploy/stack.sh
# One after another: building everything at once needs too much memory.
for service in db api proxy; do "$stack" build --quiet "$service"; done

"$stack" up -d --wait db
"$release/deploy/backup.sh"
# The old release still serves customers here. If this fails, nothing has changed for them.
"$stack" migrate ||
  stop "the migration failed. If there was a release before, it is still running."
# Adds the demo with its brand and its guest if they are missing, and changes nothing else.
if ! grep -qx "DEMO=false" "${SETTINGS_FILE:-/etc/secondknock/settings}"; then
  "$stack" run --rm --no-deps -T api python -m secondknock.admin ensure-demo ||
    stop "the demo could not be set up. If there was a release before, it is still running."
fi

if start "$release"; then
  if [ "$current" != "$release" ]; then
    ln -sfn "$release" "$base/current"
    if [ -n "$current" ]; then ln -sfn "$current" "$base/previous"; fi
  fi
else
  "$stack" logs --tail 30 api worker proxy >&2
  if [ -z "$current" ] || [ "$current" = "$release" ]; then
    stop "it does not answer, and there is no other release to go back to"
  fi
  start "$current" || stop "it does not answer, and going back failed too"
  stop "it does not answer. $(basename "$current") is running again."
fi

# Keep this release and the one before it.
previous=$(readlink "$base/previous" || true)
for old in "$base"/releases/*; do
  if [ "$old" != "$release" ] && [ "$old" != "$previous" ]; then
    docker image rm "secondknock-backend:$(basename "$old")" \
      "secondknock-site:$(basename "$old")" > /dev/null 2>&1 || true
    rm -rf "$old"
  fi
done
echo "release: $(basename "$release") is running"
