#!/usr/bin/env bash
# Back up the example stack into a new folder: backup.sh <folder> [--allow-missing]
# The app stops for the few seconds this takes, so that the database and the
# files belong together. Nothing is changed or deleted. It fails when an upload
# the database knows is missing or changed; --allow-missing backs up the
# rest and lists what is not in the backup.
set -euo pipefail
usage="usage: backup.sh <new folder> [--allow-missing]"
folder=${1:?$usage}
case "${2:-}" in
  '') originals=--require-originals ;;
  --allow-missing) originals=--list-missing ;;
  *) echo "$usage" >&2; exit 2 ;;
esac
compose=(docker compose -f "$(dirname "$0")/compose.yaml" --profile worker)

umask 077
mkdir -p "$folder"
if [ -n "$(ls -A "$folder")" ]; then echo "$folder is not empty; use a new folder." >&2; exit 1; fi

running=$("${compose[@]}" ps --services --status running | grep -E '^(api|web|worker)$' || true)
finish() {
  status=$?
  # shellcheck disable=SC2086 # service names, one word each
  if [ -n "$running" ]; then "${compose[@]}" up -d --wait $running || status=1; fi
  if [ "$status" -ne 0 ]; then echo "No complete backup was made; do not rely on $folder." >&2; fi
  exit "$status"
}
trap finish EXIT
"${compose[@]}" stop api web worker
"${compose[@]}" up -d --wait postgres

"${compose[@]}" exec -T postgres pg_dump -U homelab -d homelab > "$folder/database.sql.partial"
"${compose[@]}" run --rm --no-deps -T --entrypoint sh worker -ec '
  homelab-analytics-worker backup /tmp/files '"$originals"' > /tmp/log || { cat /tmp/log >&2; exit 1; }
  homelab-analytics-worker verify-backup /tmp/files > /tmp/log || { cat /tmp/log >&2; exit 1; }
  tar -C /tmp/files -c .' > "$folder/files.tar.partial"
for name in database.sql files.tar; do
  sum=$("${compose[@]}" exec -T postgres sha256sum < "$folder/$name.partial")
  echo "${sum%% *}  $name" >> "$folder/SHA256SUMS.partial"
done
for name in database.sql files.tar SHA256SUMS; do mv "$folder/$name.partial" "$folder/$name"; done
echo "Backup complete: $folder. Keep a copy on another machine."
