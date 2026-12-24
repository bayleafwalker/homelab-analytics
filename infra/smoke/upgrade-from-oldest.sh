#!/usr/bin/env bash
# Release check: the built image upgrades a warehouse as the oldest deployed
# release left it, and a second start finds nothing to do.
set -euo pipefail
image=${1:-homelab-analytics:latest}
fixture=$(cd "$(dirname "$0")/../.." && pwd)/tests/fixtures/warehouse_schema_v0_1_2.sql
docker run --rm -i -e HOMELAB_ANALYTICS_DATA_DIR=/tmp/data "$image" sh -ec '
  cat > /tmp/old.sql
  mkdir -p /tmp/data/analytics
  python -c "import duckdb; duckdb.connect(\"/tmp/data/analytics/warehouse.duckdb\").execute(open(\"/tmp/old.sql\").read())"
  homelab-analytics-worker upgrade-warehouse | grep -q "\"status\": \"upgraded\""
  homelab-analytics-worker upgrade-warehouse | grep -q "\"status\": \"current\""
' < "$fixture"
echo "upgrade from the oldest deployed warehouse: ok"
