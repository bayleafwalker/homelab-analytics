# Operations Runbook

## Blessed startup stories

- Local demo/dev: `.env.example`, `make demo-generate`, `make demo-seed`; SQLite control plane, DuckDB warehouse, disabled identity, filesystem blob storage.
- Single-user homelab: `infra/examples/compose.yaml` plus `infra/examples/secrets/auth-local.env.example`; Postgres control plane/reporting, uploads in a folder on the data volume, and `local_single_user` break-glass auth.
- Shared OIDC deployment: `charts/homelab-analytics/values.oidc-ingress-example.yaml` plus OIDC Secret manifests; Postgres control plane/reporting, S3-compatible blob storage, and `oidc` identity.

## Deployment shape

The rest of this runbook describes the shared OIDC profile, which is the canonical deployed shape:

- API and worker on the shared Python image
- web on the dedicated Next.js image
- OIDC as the default interactive auth mode
- trusted proxy identity mode supported when `HOMELAB_ANALYTICS_IDENTITY_MODE=proxy` with explicit trusted CIDRs/header mapping
- Postgres for control-plane, metadata, and published reporting state
- DuckDB confined to worker/local warehouse flows rather than shared app-facing reads
- S3-compatible object storage for landed payloads

Use `charts/homelab-analytics/values.oidc-ingress-example.yaml` as the starting point for shared environments. It enables:

- `HOMELAB_ANALYTICS_CONTROL_PLANE_BACKEND=postgres`
- `HOMELAB_ANALYTICS_REPORTING_BACKEND=postgres`
- web ingress with TLS
- `PrometheusRule` rendering for runtime alerts

Required Secret classes for that path:

- `homelab-analytics-api-database`
- `homelab-analytics-worker-database`
- `homelab-analytics-blob-storage`
- `homelab-analytics-auth-oidc`

The web workload is API-backed and should not receive direct database credentials.

## OIDC ingress rollout

1. Create workload Secrets from the examples under `infra/examples/secrets/`.
2. Set the OIDC callback URL to `https://<public-host>/auth/callback`.
3. Render and review:

```bash
helm template homelab-analytics charts/homelab-analytics \
  -f charts/homelab-analytics/values.oidc-ingress-example.yaml
```

4. Deploy or upgrade:

```bash
helm upgrade --install homelab-analytics charts/homelab-analytics \
  -f charts/homelab-analytics/values.oidc-ingress-example.yaml
```

5. Verify:

- `kubectl get ingress,deployment,pods`
- `curl -fsS https://<public-host>/ready`
- `curl -fsS https://<public-host>/api/health` only if ingress also routes API separately outside this chart

## Auth identity-mode migration rollout

Canonical deployment input is `HOMELAB_ANALYTICS_IDENTITY_MODE`. Legacy `HOMELAB_ANALYTICS_AUTH_MODE` fallback remains temporary compatibility only, with a warning window in `v0.1.x`, a strict-gate window in `v0.2.x`, and a removal target no earlier than `v0.3.0`.

Before (legacy fallback, tolerated during migration):

```bash
HOMELAB_ANALYTICS_AUTH_MODE=oidc
# HOMELAB_ANALYTICS_IDENTITY_MODE unset
```

After (canonical, target posture):

```bash
HOMELAB_ANALYTICS_IDENTITY_MODE=oidc
# HOMELAB_ANALYTICS_AUTH_MODE unset
```

Recommended rollout sequencing:

1. Set `HOMELAB_ANALYTICS_IDENTITY_MODE` in all API/web/worker environments while leaving current `AUTH_MODE` values in place temporarily.
2. Deploy and verify `/ready`, `/auth/me`, and ingress login/callback behavior.
3. Watch API metrics for residual fallback usage (`auth_legacy_mode_fallback_startups_total`).
4. Enable strict guard: `HOMELAB_ANALYTICS_AUTH_MODE_LEGACY_STRICT=true`.
5. Remove `HOMELAB_ANALYTICS_AUTH_MODE` from workload envs once strict-guarded startup is clean.

## Rotating the bootstrap admin credential

`HOMELAB_ANALYTICS_BOOTSTRAP_ADMIN_PASSWORD` seeds the local admin the first time
the account is created and is ignored on every startup after that. Editing it on
a running deployment is a silent no-op — the secret updates, pods restart clean,
nothing is logged, and the previous password stays valid. Rotate through the
worker CLI instead:

```bash
kubectl exec deploy/<release>-homelab-analytics-worker -- \
  homelab-analytics-worker reset-local-user-password <username> <new-password>
```

The command takes the password as a positional argument, so it lands in shell
history and in the process list on the node. Prefer a shell where history is
disabled, and rotate again if the value may have been captured.

Notes:

- Update the stored secret to match afterwards. It will not change the running
  account, but leaving it stale means a future rebuild seeds the old password.
- Deleting the `local_users` row and letting the API re-bootstrap also works, and
  is the only option if no credential is known. Only the API container
  bootstraps: the worker must keep
  `HOMELAB_ANALYTICS_ENABLE_BOOTSTRAP_LOCAL_ADMIN=false`, because both containers
  share a startup path and otherwise race on the username unique constraint.
- Verify by logging in. Under `local_single_user`, a successful login writes
  `break_glass_activated` and `login_succeeded` to `auth_audit_events` and opens
  a window of `HOMELAB_ANALYTICS_BREAK_GLASS_TTL_MINUTES`. Window expiry does not
  disable the account; the next login re-opens it.
- The `/auth/users/{user_id}/password` endpoint is gated behind
  `require_unsafe_admin()` and is not a rotation path for shared deployments.

## Readiness and health

- `/health` is liveness only.
- `/ready` is the deployment readiness contract for API and web.
- Startup fails fast when configured auth settings are incomplete (`local`/`oidc` session requirements, proxy trusted-CIDR requirements, legacy strict-guard violations, and optional machine-JWT issuer/audience requirements).

Initial checks:

```bash
kubectl rollout status deploy/<release>-homelab-analytics-api
kubectl rollout status deploy/<release>-homelab-analytics-web
kubectl logs deploy/<release>-homelab-analytics-api --tail=200
kubectl logs deploy/<release>-homelab-analytics-worker --tail=200
```

If `/ready` fails:

- confirm the expected Secret names are mounted through `secretEnvFrom`
- confirm OIDC issuer, client, redirect URI, and session secret values
- for proxy mode, confirm `HOMELAB_ANALYTICS_PROXY_TRUSTED_CIDRS` and header-name settings are present
- confirm the API/worker Postgres DSNs point at reachable roles and schemas
- confirm blob-storage settings include bucket and credentials when `blob_backend=s3`

## Schema migrations

Run Postgres migrations before deployment or after pulling schema-affecting changes.

Default path (recommended) applies both tracks:

```bash
make db-migrate-postgres POSTGRES_DSN=postgresql://...
```

Use targeted commands only when you need to isolate blast radius:

```bash
make db-migrate-postgres-control-plane POSTGRES_DSN=postgresql://...
make db-migrate-postgres-run-metadata POSTGRES_DSN=postgresql://...
```

When to run each:

- `db-migrate-postgres-control-plane`: source/contract/asset catalogs, scheduling/dispatch, provenance, auth, and control-plane config changes.
- `db-migrate-postgres-run-metadata`: ingestion run-history and run-issue schema changes only.
- `db-migrate-postgres`: standard operator path for normal releases or when unsure.

### Upgrading a warehouse created by an earlier release

Table creation is create-if-missing only, so a long-lived warehouse keeps the old columns of
its derived marts. Run this before the API and worker start, on every start (for example an
init container after the PostgreSQL migrations, with the data volume and the reporting
settings):

```bash
homelab-analytics-worker upgrade-warehouse --check   # what would change
homelab-analytics-worker upgrade-warehouse
```

On a current or fresh install it reads the catalogues only and exits 0. Otherwise it refuses
(exit 2, nothing changed) on any difference it cannot fix, copies the warehouse to
`analytics/upgrade-copies/`, adds the columns, rebuilds those marts from facts, republishes
them and verifies that fact rows are unchanged. It needs free space of twice the warehouse
size plus 200 MiB. Exit 1 means it stopped part-way: run it again. It includes the
currency-separation upgrade described below.

It also reads bank references from the kept files of imports that an earlier release loaded
(`imports_read` in the output), rebuilds the totals and republishes them, so that moves between
two imported accounts are left out without uploading again. A kept file that cannot be read is
listed in `imports_unreadable`, its transactions stay counted, and the next start tries again;
none of this stops the app from starting. While the file of an account import that counts cannot
be read, new account imports are refused, because nothing can tell whether they would count twice.
A file that was emptied, cut off or changed counts as unreadable too: the upload is compared with
the checksum, and a converted copy with the row count, that every release has recorded. The remedy:
put the file back, or, only if it is gone for good, take that import back, which can't be undone
without the file. Files that the watched folder brought in the meantime were refused and are in the
failed folder (`refused-` or the run id is put before the name); nothing retries them. After the
repair, move them back to the watched folder under their own names. Releases up to 0.2.5 kept
a file with `NaN` as an amount as a valid import, although nothing of it was counted: it blocks in the
same way, and taking it back loses nothing.

The bank references are a copy: to take them back, stop the
API and worker and empty `transaction_bank_reference` and `transaction_bank_reference_run`. The
next start or import reads them again from the files. The links themselves are never stored.

To restore, stop the API and worker, copy the file named in the output over
`analytics/warehouse.duckdb`, remove `warehouse.duckdb.wal` and
`warehouse.duckdb.upgrade-in-progress` if present, and start the earlier release. The copy
holds the data as it was before the first attempt, so anything imported since is not in it.
The previous release also runs on the upgraded file, so a restore is only needed if the file
itself is wrong. Delete the copy once the upgraded install is confirmed.

### Checking the stored files

`homelab-analytics-worker check-stored-files` reads the stored files of every import that counts.
It prints yes or no per import id, nothing from the files, and exits with 1 if one is missing,
changed or cut off, or has rows that can't be booked. It changes no file and no import. Run it
with the installed release before an upgrade, and after a restore. Restore a failed file from a
backup; if it is gone for good, take that import back. An import of which only the converted copy
is left is listed too, but does not fail.

### Taking back an import

An account, loan, budget, subscription or contract-price import can be taken back from its
result page, its run page or Runs > History of files, and brought back the same way. Imports
made by earlier releases can be taken back too.

For the four kinds other than accounts, the warehouse keeps the rows of each import and builds
the kind again from the imports that count. Where two files have the same row, the one imported
last decides it. An earlier release's import is read from its kept file. If that file can't be
read, its rows stay and count as imported first. It can still be taken back, and bringing it
back restores them. `upgrade-warehouse` reports such files.

Nothing is deleted. What each write is, and how it is undone:

| Written | Undone by |
|---|---|
| `change_record` (run metadata store): who, when, in force or not. Append-only | The opposite action, which adds a record |
| `import_taken_back`, `import_change_mark` (warehouse): how far the figures have followed | Derived; they follow the newest records, also after a stop, on the next API start |
| `imported_file_run`, `imported_file_row`, `imported_file_kept` (warehouse): the rows of each loan, budget, subscription and price import | Added to only; which of them count follows the change records |
| Current transactions, those four kinds and the marts, in the warehouse and published | Recomputed from the kept observations each time |
| `reporting_publication_snapshot`: which capture each past month shows. `reporting_publication_snapshot_capture` (warehouse) keeps every capture, with the imports that counted at the time | Chosen again from the captures after each change. When the same imports count again, every month shows what it did before, whatever the order of taking back and bringing back. v0.2.6 could lose earlier months when several accounts were taken back and returned in another order; months it lost that way are not recovered |

**Two files of the same days.** The bank's own export and a plain CSV of one account can both be
loaded, in either order. A booking in both counts once, with the bank's row. The same payee and
amount on the same day is one booking, one to one, so two equal purchases stay two. So is the same
payee and amount up to five days apart, if there is only one candidate and both files also cover
the five days before and after the two. A payee and amount that comes more than once is only
matched where no booking can be hidden outside one of the files. Anything less clear is a question:
the file waits, nothing of it counts, and `/runs/<id>/overlap` shows the rows side by side.

One answer covers several questions only where every pairing that the files allow leaves the same
rows without a partner. Where equal purchases repeat near the end of a file, the page asks about
each of them, because a wrong one left over could later be paired with a booking of the next file.
What was answered stays true when more files arrive; what they leave open is asked again. A pair on the same day near the end of a file counts once, and is shown so that it can be corrected.

Waiting files, also from a watched folder or a schedule (there the file is in the failed folder),
are listed on Review, on the front page and in `GET /runs/overlaps` (`waiting`), with the number of
bookings that don't count yet. "Leave it: import nothing" ends the reminder (`left_out_file` in
`change_record`); the file can still be answered on its own page. Choices that were not sent
yet stay in that browser (`localStorage`, keys of rows only) until the file is sent or left out. `-10` and `-10.00` in plain files
are the same amount. Each answer is a `change_record` (`same_booking`) and
can be taken back on the same page; the question is then open again, listed on Review, and until it
is answered both bookings count. Taking back a long file can open questions in the shorter ones; the
answer to the request (`undecided`), Review and the front page say how many. An import that stops
after its answers were saved is finished on its own, at the latest when the API starts. A second,
different answer to a file that is imported already gets 409. The figures follow from the files that count and the answers, not
from the order of loading. `transaction_rekeyed` and `same_booking_answer` in the warehouse are
derived.

Since this version two equal rows without a bank reference in one plain file count as two bookings.
Earlier releases counted them once, so the totals of such files can rise at the upgrade. Review
then lists the bookings and months that changed, and why, until somebody presses "I have seen
this" (`transaction_recount` in the warehouse; `GET /runs/recounts`). If two equal rows are really
one payment, take the file back and upload it again without the extra row.

A schedule, a watched folder or a service token does not import a taken-back file again
(`taken_back_file`). A person can upload it again, also under another account name.

**After restoring an older warehouse.** An import made after that backup is missing from the
figures, and "Bring back" does not load it. Take it back and upload the file again. Later months
are set aside at the next take-back and shown again once their files are loaded.

**Release note, going back.** An earlier release starts on the upgraded data and shows the same
figures, with one exception: v0.2.8 and earlier don't know the answers under "Payments between
your own accounts". Once they load or take back a file or save a category, a card payment left
out by an answer counts twice again. A newer release corrects that when it starts; the answers
are kept. v0.3.2 and earlier keep the pairs already made between two files of the same days, but
refuse new files that overlap and don't follow answers. While v0.3.2 or an earlier release runs,
don't take back or bring back a file that shares bookings with another: it finds only the rows of
the changed file again, not the rows paired with them, so a booking can count twice (in a test,
79.00 instead of 68.00) until a newer release starts and works the figures out again. No restore is
needed. v0.2.6 and v0.2.7 can take back and bring back account imports
only. v0.2.5 and earlier know nothing of taken-back imports: they refuse a second upload of a
taken-back file, and can't bring one back. `infra/smoke/take-back-releases.sh` checks in CI,
with the published images, an upgrade from v0.2.3, v0.2.4 and v0.2.5 and going back to v0.3.2.

**The calendar on the front page.** Its tables (`mart_account_coverage`, `mart_almanac_transaction`)
are filled when the API starts, after an upgrade or after an earlier release has run. While they
lag behind, the page says "The calendar is being updated" and shows no figures. If that stays for
more than a few minutes, the published store can't be reached or written, or the warehouse is
busy: see the API log for "calendar not published yet", "calendar not current yet" or "figures not
updated yet". A day is known if a file covers it: by the period in the file's name
(`...YYYYMMDD-YYYYMMDD.csv`), otherwise from its first to its last booking, and never from the day
the file arrived on.

**Long files.** One upload can have 10,000 rows. The API answers nothing else during an
import, health checks included, so a longer one could be killed halfway. Split the file, for
example by year. If the API does stop in the middle of an import, the file is listed as saved,
not yet in reports, and "Retry import" or the same upload finishes it, once. Rows are added all
or none, but until then some reports may include them and others not.

### Upgrading an installed store to currency-separated reporting

Monetary marts (monthly cashflow, by-counterparty, spend by category, usage-vs-price,
utility summaries, the household overview family) keep **one row per currency** and never
convert between currencies. The warehouse and published tables of an existing install keep
the old blended shape, because table creation is create-if-missing only. Until the upgrade
runs, reads of a legacy-shaped relation fail with `503` and name this command rather than
serve blended totals.

```bash
python -m apps.worker.main upgrade-reporting --check   # read-only: states, would-alter, refusals
python -m apps.worker.main upgrade-reporting           # DDL, rebuild from facts, republish, verify
```

Stores come from the usual `HOMELAB_ANALYTICS_ANALYTICS_DATABASE_PATH`,
`HOMELAB_ANALYTICS_REPORTING_BACKEND`, `HOMELAB_ANALYTICS_REPORTING_POSTGRES_DSN` and
`HOMELAB_ANALYTICS_REPORTING_SCHEMA`. The command needs no control plane. Stop the API and
worker first (DuckDB allows one writer).

- **Machine-readable output contract:** `upgrade-reporting` writes **exactly one** JSON
  completion object to stdout (parse it with `json.loads(stdout)`; no logs, banners or
  trailing bytes), and its worker/runtime logs (and the refusal detail) go to **stderr**.
  `--check` follows the same contract with `status: check_ok`. Ordinary worker commands are
  unchanged: their logs stay on stdout. The exit code is the machine signal — `0` complete,
  `1` failed part-way (`status: incomplete`), `2` refused (`status: refused`).

- **Order:** preflight both stores, add columns to DuckDB (one transaction), rebuild marts from
  facts, add columns to PostgreSQL (one transaction; `ALTER` keeps owner, privileges and
  dependants), republish the rebuilt marts that exist, verify.
- **Refused before any change (exit 2):** a relation whose columns are neither the legacy nor the
  current shape; a PostgreSQL table the connected role does not own, or one with dependent views,
  rules, triggers, policies or referencing foreign keys; a missing warehouse file or schema; a
  held upgrade lock. Nothing is dropped or recreated.
- **Complete (exit 0)** is reported only after every step and the verification passed: fact
  rows and historical snapshot rows are byte-identical to preflight, published row counts match
  the rebuilt marts.
- **Failed part-way (exit 1, `status: incomplete`):** re-run the same command; it is idempotent.
- **Historical snapshots** written before the upgrade are never rewritten and never gain a
  currency; the API reports them as `legacy_denomination_unavailable`.
- Mixed-currency scalars (current-month net cashflow, electricity cost, next loan payment) are
  unavailable rather than summed; usage-only periods keep numeric zero with no currency.
- **Migration bookkeeping:** installed warehouses are built by create-if-missing tables and
  normally have no `schema_migrations` table; the command never needs or creates one. If the
  warehouse was bootstrapped through `migrations/duckdb`, the command records
  `0020_currency_separated_marts` in the existing `schema_migrations` (the migration is
  idempotent either way, so replaying the chain is safe).
- **Currency query parameters:** `GET /reports/cashflow-map?currency=<code>` and
  `GET /reports/spend-heatmap?currency=<code>` select one denomination. A single currency in
  the data is selected automatically. With several and none requested, the cashflow map returns
  a `multiple_currencies` disclosure with no flows, and the heatmap returns an empty grid plus
  `currencies` (the codes to request). Nothing is converted or combined. Dated `as_of` reads
  that hit a snapshot from before the upgrade return `as_of_status=legacy_denomination_unavailable`
  with no rows (distinct from `snapshot` with zero rows and from `no_history`).

## Alert signals

The chart can now render `PrometheusRule` alerts for:

- unavailable API deployment replicas
- unavailable web deployment replicas
- `worker_stale_dispatches`
- `worker_oldest_heartbeat_age_seconds`
- `worker_failed_dispatch_ratio`
- `increase(auth_failures_total[5m])`
- `auth_service_tokens_expiring_7d`

Recommended operator response:

- API/web unavailable:
  inspect `kubectl describe deploy`, `kubectl describe pod`, and `/ready` logs first
- stale dispatches:
  inspect `/control/execution` in the web UI or `python -m apps.worker.main list-schedule-dispatches`
- old worker heartbeat:
  inspect `python -m apps.worker.main list-worker-heartbeats` and worker pod logs
- high auth failures:
  inspect `/control/auth-audit`, reverse-proxy logs, and recent OIDC/provider changes
- expiring service tokens:
  rotate through the `/control` admin page before the seven-day window closes

SLO-based alerts (API availability burn rate, latency, source freshness,
refresh success, worker liveness, backup recency) render in a second rule
group when `monitoring.prometheusRule.slo.enabled` is true. The SLOs, error
budgets, metric catalog, the Grafana dashboard (`monitoring.grafanaDashboard`)
and the per-alert response are in [slo.md](slo.md).

## Worker recovery steps

When queue execution is degraded:

```bash
python -m apps.worker.main list-worker-heartbeats
python -m apps.worker.main list-schedule-dispatches
python -m apps.worker.main recover-stale-schedule-dispatches
```

The recovery command is safe for expired running claims only. Do not run it as a substitute for normal queue processing.

## Backup and restore

Use `python -m apps.worker.main backup <dir>`, `verify-backup <dir>` and `restore <dir> [--force]` for the file-backed stores (SQLite control plane, DuckDB warehouse, filesystem landing). A running worker can take retained, verified bundles itself between dispatches (`HOMELAB_ANALYTICS_BACKUP_INTERVAL_SECONDS`), and `restore-drill` proves the newest bundle restores into scratch. For Postgres and object storage, use `pg_dump` and bucket mirroring. The full procedure, including the refusal rules and the restore drill, is in [backup-and-restore.md](backup-and-restore.md).
