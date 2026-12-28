#!/usr/bin/env bash
# Release check with the published images of earlier releases, on Postgres as
# deployed: files they imported can be taken back and brought back after the
# upgrade, and the previous release still reads the data afterwards.
#
# SMOKE_SOURCE=<checkout> runs that source in the image, to try it without a build.
set -euo pipefail
image=${1:-homelab-analytics:latest}
released=ghcr.io/bayleafwalker/homelab-analytics
previous=v0.3.2
[ "$image" != "$released:$previous" ] || { echo "test another image than $previous itself" >&2; exit 1; }
here=$(cd "$(dirname "$0")" && pwd)
name=homelab-take-back-smoke-$$
trap 'docker rm -f "$name" >/dev/null 2>&1 || true
  docker volume rm "$name" >/dev/null 2>&1 || true
  docker network rm "$name" >/dev/null 2>&1 || true' EXIT

docker network create "$name" >/dev/null
docker volume create "$name" >/dev/null
docker run -d --name "$name" --network "$name" -e POSTGRES_USER=homelab \
  -e POSTGRES_PASSWORD=homelab -e POSTGRES_DB=homelab postgres:16-alpine >/dev/null
for attempt in $(seq 1 60); do
  # Over TCP: the first server, during initialisation, listens on the socket only.
  docker exec "$name" pg_isready -q -h 127.0.0.1 -U homelab && break
  [ "$attempt" -lt 60 ] || { echo "Postgres did not start" >&2; exit 1; }
  sleep 1
done

step() {
  local run_image=$1; shift
  local mounts=()
  if [ "$run_image" = "$image" ] && [ -n "${SMOKE_SOURCE:-}" ]; then
    for part in apps packages migrations; do
      mounts+=(-v "$SMOKE_SOURCE/$part:/app/$part:ro")
    done
  fi
  echo "== $run_image: $*"
  docker run --rm --network "$name" -v "$name:/data" "${mounts[@]}" \
    -v "$here/take_back_releases.py:/smoke/step.py:ro" \
    -e PYTHONPATH=/app \
    -e HOMELAB_ANALYTICS_DATA_DIR=/data \
    -e HOMELAB_ANALYTICS_CONTROL_PLANE_BACKEND=postgres \
    -e HOMELAB_ANALYTICS_REPORTING_BACKEND=postgres \
    -e HOMELAB_ANALYTICS_POSTGRES_DSN="postgresql://homelab:homelab@$name:5432/homelab" \
    -e HOMELAB_ANALYTICS_IDENTITY_MODE=disabled \
    -e HOMELAB_ANALYTICS_ENABLE_UNSAFE_ADMIN=true \
    "$run_image" sh -ec '
      python /smoke/step.py migrate
      python -m apps.worker.main upgrade-warehouse >/dev/null 2>/tmp/log || { cat /tmp/log; exit 1; }
      python /smoke/step.py "$@"' step "$@"
}

step "$released:v0.2.3" import Current "Joint household"
step "$released:v0.2.4" import Savings budgets loan-repayments
step "$released:v0.2.5" import Card
step "$released:$previous" import subscriptions contract-prices
step "$image" take-back
step "$released:$previous" revert
step "$image" again
echo "take back across releases: ok"
