#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

fail() {
  echo "error: $*" >&2
  exit 1
}

warn() {
  echo "warning: $*" >&2
}

load_env() {
  cd "$ROOT"
  # shellcheck disable=SC1091
  source "$ROOT/.envrc"
  [[ -n "${SPRINTCTL_DB:-}" ]] || fail "SPRINTCTL_DB is not set after sourcing .envrc"
  [[ -n "${KCTL_DB:-}" ]] || fail "KCTL_DB is not set after sourcing .envrc"
}

require_var() {
  local name="$1"
  [[ -n "${!name:-}" ]] || fail "$name is required"
}

python_bin() {
  if [[ -x "$ROOT/.venv/bin/python" ]]; then
    echo "$ROOT/.venv/bin/python"
    return
  fi
  command -v python3 || command -v python
}

node_bin() {
  if command -v node >/dev/null 2>&1; then
    command -v node
    return
  fi
  if [[ -x "$ROOT/.tooling/node-v20.20.1-linux-x64/bin/node" ]]; then
    echo "$ROOT/.tooling/node-v20.20.1-linux-x64/bin/node"
    return
  fi
  return 1
}

runtime_session_id() {
  if [[ -n "${SPRINTCTL_RUNTIME_SESSION_ID:-}" ]]; then
    printf '%s' "$SPRINTCTL_RUNTIME_SESSION_ID"
    return
  fi
  if [[ -n "${CODEX_THREAD_ID:-}" ]]; then
    printf '%s' "$CODEX_THREAD_ID"
  fi
}

truthy() {
  case "${1:-}" in
    1|true|TRUE|yes|YES|on|ON) return 0 ;;
    *) return 1 ;;
  esac
}

remote_offline_allowed() {
  truthy "${ALLOW_OFFLINE_SPRINTCTL:-0}"
}

sprintctl_url_host_port() {
  require_var SPRINTCTL_URL
  "$(python_bin)" - "$SPRINTCTL_URL" <<'PY'
from __future__ import annotations

import sys
from urllib.parse import urlparse

url = urlparse(sys.argv[1])
host = url.hostname
port = url.port
if not host:
    raise SystemExit("SPRINTCTL_URL does not include a host")
if port is None:
    port = 5432 if url.scheme.startswith("postgres") else 443
print(f"{host} {port}")
PY
}

tcp_check_sprintctl_url() {
  local host port
  read -r host port < <(sprintctl_url_host_port)
  if command -v nc >/dev/null 2>&1; then
    nc -z -w "${SPRINTCTL_TCP_TIMEOUT:-3}" "$host" "$port" >/dev/null 2>&1 \
      || fail "sprintctl remote TCP check failed for ${host}:${port}"
  else
    timeout "${SPRINTCTL_TCP_TIMEOUT:-3}" bash -c ":</dev/tcp/$host/$port" >/dev/null 2>&1 \
      || fail "sprintctl remote TCP check failed for ${host}:${port}"
  fi
  echo "sprintctl remote TCP ok: ${host}:${port}"
}

run_sprintctl_or_offline() {
  local description="$1"
  shift
  if ( "$@" ); then
    return 0
  fi
  if remote_offline_allowed; then
    warn "$description failed; ALLOW_OFFLINE_SPRINTCTL=1 set, continuing in deferred sprintctl closeout mode"
    return 0
  fi
  fail "$description failed"
}

agent_preflight() {
  load_env
  py="$(python_bin)"
  echo "python: $("$py" --version 2>&1)"
  command -v sprintctl >/dev/null 2>&1 || fail "sprintctl is not on PATH"
  node="$(node_bin)" || fail "node is not on PATH and repo-local node is missing"
  echo "node: $("$node" --version 2>&1)"
  "$py" - <<'PY'
from __future__ import annotations

import importlib

modules = [
    "botocore.retries",
    "duckdb",
    "mypy",
    "mypy_extensions",
    "pluggy",
    "pytest",
    "ruff",
]
missing = []
for module in modules:
    try:
        importlib.import_module(module)
    except Exception as exc:  # noqa: BLE001 - preflight should classify setup failures.
        missing.append(f"{module}: {exc}")
if missing:
    raise SystemExit("missing or broken Python verification imports:\n" + "\n".join(missing))
PY
  sprintctl --help >/dev/null
  if ! "$py" - <<'PY'
from __future__ import annotations

import importlib

for module in ("psycopg",):
    importlib.import_module(module)
PY
  then
    fail "sprintctl remote extras appear unavailable; reinstall with sprintctl[remote]"
  fi
  run_sprintctl_or_offline "sprintctl health" sprintctl_health
}

sprintctl_health() {
  load_env
  command -v sprintctl >/dev/null 2>&1 || fail "sprintctl is not on PATH"
  # Served mode reaches the tracker through a profile, not SPRINTCTL_URL.
  if [[ "${SPRINTCTL_BACKEND:-}" != "served" ]]; then
    tcp_check_sprintctl_url
  fi
  if [[ -n "${ITEM:-}" ]]; then
    sprintctl item show --id "$ITEM" --json >/dev/null
    echo "sprintctl item ok: $ITEM"
  else
    sprintctl sprint list --json >/dev/null
    echo "sprintctl sprint list ok"
  fi
}

reserve_preflight() {
  load_env
  require_var ITEM
  sprintctl_health
  args=(reservation reserve --item-id "$ITEM" --json)
  if [[ -n "${ACTOR:-}" ]]; then
    args+=(--actor "$ACTOR")
  fi
  session_id="$(runtime_session_id)"
  if [[ -n "$session_id" ]]; then
    args+=(--session-id "$session_id")
  fi
  sprintctl "${args[@]}"
  if [[ "$(item_status)" != "active" ]]; then
    set_item_status active
  fi
}

item_status() {
  sprintctl item show --id "$ITEM" --json \
    | "$(python_bin)" -c 'import json, sys; print(json.load(sys.stdin)["item"]["status"])'
}

# Served mode records the authenticated identity and refuses an actor override.
set_item_status() {
  local status_args=(item status --id "$ITEM" --status "$1" --json)
  if [[ "${SPRINTCTL_BACKEND:-}" != "served" && -n "${ACTOR:-}" ]]; then
    status_args+=(--actor "$ACTOR")
  fi
  sprintctl "${status_args[@]}"
}

close_item() {
  load_env
  require_var ITEM
  require_var RESERVATION_ID
  sprintctl_health
  set_item_status done
  args=(reservation release --id "$RESERVATION_ID" --json)
  if [[ -n "${ACTOR:-}" ]]; then
    args+=(--actor "$ACTOR")
  fi
  sprintctl "${args[@]}"
}

cmd="${1:-}"
if [[ -z "$cmd" ]]; then
  fail "usage: tools/workflow.sh <agent-preflight|sprintctl-health|sprintctl-preflight|sprintctl-close|sprint-resume|reservation-touch|item-verify-auth|snapshot-refresh|knowledge-publish>"
fi
shift || true

case "$cmd" in
  agent-preflight)
    agent_preflight
    ;;
  sprintctl-health)
    sprintctl_health
    ;;
  sprintctl-preflight)
    reserve_preflight
    ;;
  sprintctl-close)
    close_item
    ;;
  sprint-resume)
    load_env
    args=(reservation list --json)
    if [[ -n "${ITEM:-}" ]]; then
      args+=(--item-id "$ITEM")
    fi
    sprintctl "${args[@]}"
    ;;
  reservation-touch)
    load_env
    require_var RESERVATION_ID
    args=(reservation touch --id "$RESERVATION_ID" --json)
    session_id="$(runtime_session_id)"
    if [[ -n "$session_id" ]]; then
      args+=(--session-id "$session_id")
    fi
    sprintctl "${args[@]}"
    ;;
  item-verify-auth)
    load_env
    require_var PY_FILES
    require_var TESTS
    py="$(python_bin)"
    read -r -a py_files <<< "${PY_FILES}"
    read -r -a tests <<< "${TESTS}"
    "$py" -m ruff check "${py_files[@]}"
    "$py" -m mypy "${py_files[@]}"
    "$py" -m pytest "${tests[@]}" -x --tb=short
    "$py" -m pytest tests/test_architecture_contract.py -x --tb=short
    ;;
  snapshot-refresh)
    load_env
    args=(render --output "$ROOT/docs/sprint-snapshots/sprint-current.txt")
    if [[ -n "${SPRINT_ID:-}" ]]; then
      args+=(--sprint-id "$SPRINT_ID")
    fi
    # `sprintctl render` is not in the Vuoro served catalog and the repo marker
    # forbids the local backend, so fall back to rendering from the served JSON
    # commands rather than leaving the snapshot to be hand-edited.
    if ! sprintctl "${args[@]}" 2>/dev/null; then
      py="$(python_bin)"
      sprint_id="${SPRINT_ID:-$(sprintctl sprint show --json | "$py" -c 'import json,sys; print(json.load(sys.stdin)["id"])')}"
      [[ -n "$sprint_id" ]] || fail "cannot resolve a sprint to render"
      "$py" "$ROOT/tools/render_sprint_snapshot.py" --sprint-id "$sprint_id" \
        --output "$ROOT/docs/sprint-snapshots/sprint-current.txt"
    fi
    ;;
  knowledge-publish)
    load_env
    require_var CANDIDATE
    require_var CATEGORY
    require_var BODY
    args=(publish --id "$CANDIDATE" --body "$BODY" --category "$CATEGORY")
    if [[ -n "${TITLE:-}" ]]; then
      args+=(--title "$TITLE")
    fi
    if [[ -n "${TAGS:-}" ]]; then
      args+=(--tags "$TAGS")
    fi
    if truthy "${COORDINATION:-0}"; then
      args+=(--coordination)
    fi
    kctl "${args[@]}"
    kctl render --output "$ROOT/docs/knowledge/knowledge-base.md"
    ;;
  *)
    fail "unknown command: $cmd"
    ;;
esac
