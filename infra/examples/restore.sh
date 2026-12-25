#!/usr/bin/env bash
# Restore a backup.sh folder into the example stack: restore.sh <folder> [--force]
# Refuses a stack that already holds data unless --force is given; --force
# replaces that data, so run backup.sh first.
#
# Everything is checked, and the database loaded under another name, before
# anything changes. While files are being replaced there is no database called
# "homelab", so a restore that stopped half-way cannot be mistaken for a
# working app: it does not start until the restore has been repeated.
set -euo pipefail
usage="usage: restore.sh <backup folder> [--force]"
folder=${1:?$usage}
force=${2:-}
case "$force" in ''|--force) ;; *) echo "$usage" >&2; exit 2 ;; esac
compose=(docker compose -f "$(dirname "$0")/compose.yaml" --profile worker)
psql() { "${compose[@]}" exec -T -e PGOPTIONS='-c client_min_messages=warning' postgres psql -U homelab -v ON_ERROR_STOP=1 -qAt "$@"; }
exists() { [ "$(psql -d postgres -c "SELECT count(*) FROM pg_database WHERE datname = '$1'")" = 1 ]; }
in_worker() { "${compose[@]}" run --rm --no-deps -T --entrypoint sh worker -ec "$1" < "$folder/files.tar"; }

for name in database.sql files.tar SHA256SUMS; do
  if [ ! -f "$folder/$name" ]; then
    echo "$folder is not a complete backup: $name is missing. Nothing was changed." >&2; exit 1
  fi
done

running=$("${compose[@]}" ps --services --status running | grep -E '^(api|web|worker)$' || true)
state=unchanged
finish() {
  status=$?
  if [ "$status" -eq 0 ]; then exit 0; fi
  if [ "$state" = unchanged ]; then
    psql -d postgres -c 'DROP DATABASE IF EXISTS homelab_restore' || true
    if ! exists homelab; then
      echo "An earlier restore stopped half-way, so the app cannot start. Repeat it with a good backup and --force." >&2
    elif [ -n "$running" ]; then
      # shellcheck disable=SC2086 # service names, one word each
      "${compose[@]}" up -d --wait $running || true
      echo "Not restored. Nothing was changed; the app runs as before." >&2
    else
      echo "Not restored. Nothing was changed; the app is stopped, as it was before." >&2
    fi
  else
    echo "THE RESTORE STOPPED HALF-WAY. The app stays stopped and cannot start." >&2
    echo "Solve the error above, then repeat: $0 $folder --force" >&2
  fi
  exit "$status"
}
trap finish EXIT

"${compose[@]}" up -d --wait postgres
for name in database.sql files.tar; do
  sum=$("${compose[@]}" exec -T postgres sha256sum < "$folder/$name")
  if ! grep -qxF "${sum%% *}  $name" "$folder/SHA256SUMS"; then
    echo "$folder/$name is damaged: its checksum differs from SHA256SUMS." >&2; exit 1
  fi
done
if [ -z "$force" ]; then
  used=$(exists homelab && psql -d homelab -c "SELECT count(*) FROM information_schema.schemata WHERE schema_name IN ('control', 'reporting')" || echo 1)
  if [ "$used" != 0 ] || ! in_worker '[ -z "$(find /data/landing /data/analytics -type f 2>/dev/null | head -n 1)" ]'; then
    echo "This stack already holds data. Run backup.sh, then repeat with --force." >&2; exit 1
  fi
fi
in_worker '
  mkdir /tmp/files && tar -C /tmp/files -x
  homelab-analytics-worker verify-backup /tmp/files > /tmp/log || { cat /tmp/log >&2; exit 1; }'
psql -d postgres -c 'DROP DATABASE IF EXISTS homelab_restore' -c 'CREATE DATABASE homelab_restore'
psql -d homelab_restore -1 < "$folder/database.sql" > /dev/null

# From here on things change.
"${compose[@]}" stop api web worker
if exists homelab; then
  psql -d postgres -c 'DROP DATABASE IF EXISTS homelab_replaced'
  psql -d postgres -c 'ALTER DATABASE homelab RENAME TO homelab_replaced'
else
  # Repeating a restore that stopped: start again what it had stopped.
  running=$("${compose[@]}" ps -a --services | grep -E '^(api|web|worker)$' || true)
fi
state=changing
in_worker '
  mkdir /tmp/files && tar -C /tmp/files -x
  homelab-analytics-worker restore /tmp/files --force > /tmp/log || { cat /tmp/log >&2; exit 1; }'
psql -d postgres -c 'ALTER DATABASE homelab_restore RENAME TO homelab'
state=restored
psql -d postgres -c 'DROP DATABASE IF EXISTS homelab_replaced' || true
services=$(printf '%s\n' api web $running | sort -u)
# shellcheck disable=SC2086 # service names, one word each
if ! "${compose[@]}" up -d --wait $services; then
  echo "The data is restored, but the app did not start; see the messages above." >&2
  trap - EXIT; exit 1
fi
echo "Restored from $folder."
if [ -n "$force" ]; then
  echo "Files uploaded after the backup are still in /data/landing, but the app no longer lists them."
fi
