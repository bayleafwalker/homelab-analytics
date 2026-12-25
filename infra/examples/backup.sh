#!/usr/bin/env bash
# Back up the example stack into a new folder: backup.sh <folder>
# The app stops for the few seconds this takes, so that the database and the
# files belong together. Nothing is changed or deleted.
set -euo pipefail
folder=${1:?usage: backup.sh <new folder>}
compose=(docker compose -f "$(dirname "$0")/compose.yaml" --profile worker)

umask 077
mkdir -p "$folder"
if [ -n "$(ls -A "$folder")" ]; then echo "$folder is not empty; use a new folder." >&2; exit 1; fi

mapfile -t running < <("${compose[@]}" ps --services --status running | grep -E '^(api|web|worker)$')
restart() { if [ "${#running[@]}" -gt 0 ]; then "${compose[@]}" up -d --wait "${running[@]}"; fi; }
trap restart EXIT
"${compose[@]}" stop api web worker
"${compose[@]}" up -d --wait postgres

"${compose[@]}" exec -T postgres pg_dump -U homelab -d homelab > "$folder/database.sql.partial"
"${compose[@]}" run --rm --no-deps -T --entrypoint sh worker -ec '
  for step in backup verify-backup; do
    homelab-analytics-worker "$step" /tmp/files > /tmp/log || { cat /tmp/log >&2; exit 1; }
  done
  tar -C /tmp/files -c .' > "$folder/files.tar.partial"
mv "$folder/database.sql.partial" "$folder/database.sql"
mv "$folder/files.tar.partial" "$folder/files.tar"
echo "Backup complete: $folder. Keep a copy on another machine."
