#!/usr/bin/env bash
# Prove that a new user can start the example, and that an upload survives a
# restart and a restore: pull and build everything, import the synthetic sample,
# restart, back up, delete the volumes, restore, compare.
# It runs the documented files and scripts in a Compose project of its own and
# removes that project's volumes. Ports 8080 and 8081 must be free.
set -euo pipefail
cd "$(dirname "$0")/../.."
export COMPOSE_PROJECT_NAME=${COMPOSE_PROJECT_NAME:-homelab-analytics-example-smoke}
sample=infra/examples/demo-data/canonical/account_transactions.csv
api=http://127.0.0.1:8080
work=$(mktemp -d)
compose() { docker compose -f infra/examples/compose.yaml "$@"; }
cleanup() {
  status=$?
  if [ "$status" -ne 0 ]; then compose --profile worker logs --tail 40 >&2 || true; fi
  compose --profile worker down -v --remove-orphans || true
  rm -rf "$work"
  exit "$status"
}
trap cleanup EXIT

sign_in() {
  curl -fsS -o /dev/null -c "$work/cookies" -H 'content-type: application/json' \
    -d '{"username":"admin","password":"replace-me-local-admin-password"}' "$api/auth/login"
}
# The stored upload byte for byte, the import's detail (read from its stored
# manifest) and the monthly figures.
snapshot() {
  sign_in
  compose exec -T api python - "$(jq -r .raw_path "$work/run.json")" >"$work/$1.file" <<'PY'
import sys
from packages.shared.settings import AppSettings
from packages.storage.runtime import build_blob_store
sys.stdout.buffer.write(build_blob_store(AppSettings.from_env()).read_bytes(sys.argv[1]))
PY
  cmp "$sample" "$work/$1.file"
  curl -fsS -b "$work/cookies" "$api/runs/$run_id" | jq -S 'del(.recovery)' >"$work/$1.run"
  curl -fsS -b "$work/cookies" "$api/reports/monthly-cashflow" | jq -S .rows >"$work/$1.figures"
  jq -e 'length > 0' "$work/$1.figures" >/dev/null
}
same() {
  cmp "$work/first.run" "$work/$1.run"
  cmp "$work/first.figures" "$work/$1.figures"
  echo "ok: file and figures unchanged after $1"
}

compose pull --ignore-buildable
compose build api web
compose up -d --wait api web
curl -fsS -o /dev/null http://127.0.0.1:8081/health
sign_in
curl -fsS -b "$work/cookies" -H "x-csrf-token: $(awk '$6 == "homelab_analytics_csrf" {print $7}' "$work/cookies")" \
  -F "file=@$sample" -F source_name=example-smoke "$api/ingest/account-transactions" | jq .run >"$work/run.json"
run_id=$(jq -er .run_id "$work/run.json")
snapshot first
echo "ok: started and imported $sample"

compose down
compose up -d --wait api web
snapshot restart
same restart

infra/examples/backup.sh "$work/backup"
if infra/examples/restore.sh "$work/backup"; then echo "restore overwrote a stack in use" >&2; exit 1; fi
compose down -v
infra/examples/restore.sh "$work/backup"
snapshot restore
same restore
compose --profile worker up -d worker
infra/examples/restore.sh "$work/backup" --force
compose ps --services --status running | grep -qx worker
snapshot forced-restore
same forced-restore

# A damaged backup changes nothing, and the app keeps running.
cp -r "$work/backup" "$work/bad"
echo 'SELECT no_such_function();' >>"$work/bad/database.sql"
must_fail() { if "$@"; then echo "should have failed: $*" >&2; exit 1; fi; }
must_fail infra/examples/restore.sh "$work/bad" --force
sum=$(sha256sum <"$work/bad/database.sql")
sed -i "s/^.*  database.sql$/${sum%% *}  database.sql/" "$work/bad/SHA256SUMS"
must_fail infra/examples/restore.sh "$work/bad" --force
snapshot damaged-backup
same damaged-backup

# A restore that stops half-way leaves an app that cannot start; repeating it repairs that.
upload=$(jq -r .raw_path "$work/run.json")
compose exec -T api sh -c "rm '$upload' && mkdir -p '$upload/in-the-way'"
must_fail infra/examples/restore.sh "$work/backup" --force
must_fail compose run --rm --no-deps worker list-runs >/dev/null 2>&1
compose run --rm --no-deps -T --entrypoint rm worker -r "$upload"
must_fail infra/examples/restore.sh "$work/backup"
infra/examples/restore.sh "$work/backup" --force
compose ps --services --status running | grep -qx worker
snapshot repeated-restore
same repeated-restore

# A backup without a recorded upload is refused.
compose exec -T api rm "$upload"
must_fail infra/examples/backup.sh "$work/incomplete"
infra/examples/backup.sh "$work/rest" --allow-missing 2>"$work/rest.log" || { cat "$work/rest.log" >&2; exit 1; }
grep -F "$(basename "$upload")" "$work/rest.log"
echo "example stack: ok"
