#!/usr/bin/env bash
# Saves the database to a file, checks the file, and deletes copies older than 7 days.
# Runs every night on the server, and before every migration.
set -euo pipefail
stack=$(dirname "${BASH_SOURCE[0]}")/stack.sh
folder=${BACKUP_DIR:-/var/backups/secondknock}

# The copy holds customer data: only root may read it.
umask 077
mkdir -p "$folder"
file=$folder/$(date -u +%Y-%m-%dT%H-%M-%SZ).dump
trap 'rm -f "$file.part"' EXIT
"$stack" exec -T db pg_dump -U postgres --format=custom secondknock > "$file.part" < /dev/null
"$stack" exec -T db pg_restore --list < "$file.part" > /dev/null
mv "$file.part" "$file"
# Only after a good copy, so old ones stay if copying breaks.
find "$folder" -name '*.dump' -mtime +6 -delete
echo "backup: $file"
