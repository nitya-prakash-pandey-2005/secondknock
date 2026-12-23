#!/usr/bin/env bash
# Runs on your own computer, in Git Bash. Sends the last commit to the server and starts it.
#   bash deploy/release.sh <host>             release
#   bash deploy/release.sh <host> rollback    go back to the release before
# Set SSH_KEY and SSH_USER if yours are not the defaults below.
set -euo pipefail
host=${1:?name the server, for example: bash deploy/release.sh secondknock.example.com}
action=${2:-release}
key=${SSH_KEY:-$HOME/.ssh/id_ed25519}
user=${SSH_USER:-azureuser}
repo=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)

if [ ! -r "$key" ]; then
  echo "release: no SSH key at $key. Set SSH_KEY to its path." >&2
  exit 1
fi
on_server() { ssh -i "$key" -o IdentitiesOnly=yes "$user@$host" "sudo bash -c '$1'"; }

case $action in
  rollback)
    on_server "exec /opt/secondknock/current/deploy/activate.sh rollback" < /dev/null
    ;;
  release)
    commit=$(git -C "$repo" rev-parse HEAD)
    if [ -n "$(git -C "$repo" status --porcelain)" ]; then
      echo "release: note: changes that are not committed are not sent" >&2
    fi
    echo "release: sending $commit"
    # The code travels over SSH, so the server needs no GitHub login. It is unpacked beside
    # the final place first: a broken connection then leaves no half-written release.
    git -C "$repo" archive "$commit" | on_server "set -e
      to=/opt/secondknock/releases/$commit
      rm -rf \$to.new
      mkdir -p \$to.new
      tar -x -C \$to.new
      rm -rf \$to
      mv \$to.new \$to
      exec \$to/deploy/activate.sh < /dev/null"
    ;;
  *)
    echo "release: unknown action $action" >&2
    exit 1
    ;;
esac
