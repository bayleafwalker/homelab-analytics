#!/usr/bin/env bash
# Restore a backup.sh folder into the example stack: restore.sh <folder> [--force]
# Refuses to touch a stack that already holds data unless --force is given;
# --force replaces that data, so run backup.sh first.
set -euo pipefail
folder=${1:?usage: restore.sh <backup folder> [--force]}
force=${2:-}
case "$force" in ''|--force) ;; *) echo "Unknown option: $force" >&2; exit 2 ;; esac
compose=(docker compose -f "$(dirname "$0")/compose.yaml" --profile worker)

if ! tail -n 20 "$folder/database.sql" | grep -q 'PostgreSQL database dump complete' \
  || ! tar -tf "$folder/files.tar" >/dev/null; then
  echo "$folder is not a complete backup; nothing was changed." >&2; exit 1
fi

"${compose[@]}" up -d --wait postgres
psql=("${compose[@]}" exec -T postgres psql -U homelab -d homelab -v ON_ERROR_STOP=1 -q)
used=$("${psql[@]}" -At -c "SELECT count(*) FROM information_schema.schemata WHERE schema_name IN ('control', 'reporting')")
if [ "$used" != 0 ] && [ -z "$force" ]; then
  echo "This stack already holds data; nothing was changed. Run backup.sh, then repeat with --force." >&2
  exit 1
fi

"${compose[@]}" stop api web worker
# Checks the files before writing any of them.
"${compose[@]}" run --rm --no-deps -T --entrypoint sh worker -ec '
  mkdir /tmp/files && tar -C /tmp/files -x
  homelab-analytics-worker restore /tmp/files '"$force"' > /tmp/log || { cat /tmp/log >&2; exit 1; }' \
  < "$folder/files.tar"
# One transaction: the database is either the old one or the restored one.
{ echo 'DROP SCHEMA IF EXISTS control, reporting CASCADE;'; cat "$folder/database.sql"; } \
  | "${psql[@]}" -1 >/dev/null
"${compose[@]}" up -d --wait api web
echo "Restored from $folder."
