# Examples

## Start the example

You need Docker with Compose 2.24 or newer, and ports 8080 and 8081 free. From the repository root:

```bash
docker compose -f infra/examples/compose.yaml up -d --build --wait api web
```

The first start builds the app, which takes a few minutes. Then open <http://localhost:8081>, sign in with the user and password from `secrets/auth-local.env.example`, and upload `demo-data/canonical/account_transactions.csv` to try it. `make first-run` does the same and loads all the synthetic demo data.

- **Where uploads go.** Every uploaded file is kept unchanged in the folder `/data/landing` on the `homelab_analytics_data` volume. There is no storage server. Settings and accounts are in Postgres.
- **Who can reach it.** The app answers on this machine only (`127.0.0.1`); Postgres opens no port. The example password and session secret are public. Before you use real data, copy `secrets/auth-local.env.example` to `secrets/auth-local.env` (Git ignores it) and set your own values there, before the first start: the password in the file only applies when the user is first created. Do this before you open a port to your network, too.
- **Stop.** `docker compose -f infra/examples/compose.yaml down` keeps your data. Adding `-v` deletes it.
- **Scheduled imports.** Add `--profile worker` to run the optional worker.

## Back up and restore

```bash
infra/examples/backup.sh ~/homelab-backup-2026-12-25
infra/examples/restore.sh ~/homelab-backup-2026-12-25
```

`backup.sh` stops the app briefly, writes `database.sql`, `files.tar` (uploads and calculated figures) and their checksums into the new folder, and starts the app again. It fails and names the files when an upload that the database lists is missing or changed; if such a file is gone for good, `--allow-missing` backs up the rest and lists what is not in the backup. The backup holds your bank data: keep a copy on another machine, and keep it private. `secrets/auth-local.env` is not in it.

`restore.sh` fills an empty stack, for example on a new machine with the same release. It refuses a stack that already holds data; `--force` replaces that data, so take a backup first. Files uploaded after the backup then stay on the disk, but the app no longer lists them.

It checks the whole backup and loads the database beside the current one before it changes anything, so a damaged backup changes nothing. If it stops later, for example because the disk is full, it says so, and the app cannot start until you repeat the restore with a good backup and `--force`.

## Coming from the MinIO example

Up to release 0.2.6 this example kept uploads in MinIO. MinIO ended its community edition: its repository is archived and its public images are gone, so that example no longer starts on a new machine. Your files are still in the `homelab_analytics_minio` volume. To move them, from the repository root:

```bash
# 1. Stop the old stack, also if you have already updated. Do not add -v: that would delete your data.
docker compose -f infra/examples/compose.yaml down --remove-orphans

# 2. Copy every file to the folder and check it against the recorded imports.
docker compose -f infra/examples/compose.yaml -f infra/examples/compose-move-from-minio.yaml build api web move-files
docker compose -f infra/examples/compose.yaml -f infra/examples/compose-move-from-minio.yaml run --rm move-files

# 3. Only when step 2 says "status": "complete": start the new stack.
docker compose -f infra/examples/compose.yaml -f infra/examples/compose-move-from-minio.yaml down
docker compose -f infra/examples/compose.yaml up -d --wait api web
```

If you update without step 2, nothing is lost, but the app refuses new account files until the old ones are copied: it could not check them for bookings that would count twice.

The copy only reads the bucket and can be run again; it never replaces a file with different content. If it reports `incomplete`, it lists what is missing. Your old volume stays as it was, so going back to the old example still works for everything uploaded before the move. It cannot open files uploaded after the move; they come back when you return to this example. You can then run step 2 again to fetch what you uploaded in between. Remove the volume only after you have checked some old imports and taken a backup: `docker volume rm examples_homelab_analytics_minio` (the prefix is your Compose project name).

If you changed the MinIO user, password or bucket, set `MINIO_ROOT_USER`, `MINIO_ROOT_PASSWORD` or `MINIO_BUCKET` for step 2. MinIO is read with an image that Chainguard builds from source and signs; `MINIO_IMAGE` selects another, for example the old one if it is still on your machine.

## Why no storage server

The app writes each upload once and reads it back by name. On one machine a folder does that with nothing to start, configure, patch or give a password, and the app's own backup includes it. With S3 storage the backup leaves the files out.

Compared on 2026-12-25 by running `tests/test_s3_postgres_control_plane_integration.py` against each server:

| Option | Test | Memory idle | Images (amd64, arm64) | Licence, latest release | Why not here |
|---|---|---|---|---|---|
| Folder on the volume | passes | none | none needed | — | **used** |
| [Garage](https://git.deuxfleurs.fr/Deuxfleurs/garage/releases) 2.6.0 | passes | 10 MiB | both, no signature found | AGPL-3.0, 2026-11-24 | Needs a config file, keys and an RPC secret. Its [quick start](https://garagehq.deuxfleurs.fr/documentation/quick-start/) says the single-node setup is not for production |
| [Versity Gateway](https://github.com/versity/versitygw/releases) 1.12.0 | passes | 51 MiB | both, no signature found | Apache-2.0, 2026-12-07 | Keeps plain files, so the closest to a folder, but still adds a service and keys |
| [SeaweedFS](https://github.com/seaweedfs/seaweedfs/releases) 4.59 | passes | 115 MiB | both, signed | Apache-2.0, 2026-12-21 | Several services in one, with its own volume format |
| [RustFS](https://github.com/rustfs/rustfs/releases) 1.1.0 | passes | 124 MiB | both, no signature found | Apache-2.0, 2026-12-18 | Young, and frequent [security advisories](https://github.com/rustfs/rustfs/security/advisories) |
| [MinIO](https://github.com/minio/minio), Chainguard build | passes | 68 MiB | both, signed | AGPL-3.0, 2026-12-21 | Original [archived](https://github.com/minio/minio); the free build has only a `latest` tag |

Memory is a single reading a few minutes after start, with a few files stored.

If you already run S3 storage, or run several machines, set `HOMELAB_ANALYTICS_BLOB_BACKEND=s3` ([configuration](../../docs/runbooks/configuration.md#s3)); the Helm examples do. The key needs the permissions `s3:PutObject`, `s3:GetObject` and `s3:ListBucket`, and `s3:CreateBucket` if the bucket does not exist yet. This repository does not maintain an example with a storage server.

## Files here

- `compose.yaml` for the single-user homelab startup story: API, web, optional worker and Postgres; uploads in a folder on the shared data volume
- `backup.sh`, `restore.sh` and `compose-move-from-minio.yaml`, described above
- `make compose-smoke` for an isolated startup check of `compose.yaml` itself. It uses the dedicated `homelab-analytics-smoke` Compose project with its own named volumes, and removes them afterwards. Ports `8080` and `8081` must be free while it runs. Another project name: `make compose-smoke COMPOSE_SMOKE_PROJECT=<name>`
- `infra/smoke/example-stack.sh` for the longer check (import, restart, backup, restore). CI runs it when the example changes and every week, because an image can disappear without any change here. GitHub stops the weekly run after 60 days without activity in a public repository; it is started again under Actions, Example stack
- API and worker reuse the shared `homelab-analytics:latest` image; web builds from the dedicated `homelab-analytics-web:latest` Next.js image
- API and web define explicit container healthchecks against `/ready` so Compose and external tooling can observe the startup contract directly
- third-party images are pinned by digest, for all platforms
- `secrets/auth-local.env.example` provides example local break-glass auth values for the Compose stack
- `secrets/*.example.yaml` provides example Kubernetes Secret manifests for bootstrap single-DSN database access, workload-scoped API/worker database access, bootstrap local auth, blob storage, OIDC session/provider credentials, and provider API credentials
- `charts/homelab-analytics/values.oidc-ingress-example.yaml` is the blessed shared OIDC startup story; it pairs with the OIDC Secret example and the API/worker/database Secret split
- `secrets/postgres-external-secret.example.yaml` shows the External Secrets Operator path for the bootstrap single-DSN database credential
- `secrets/provider-api-secret.sops.example.yaml` shows the SOPS-encrypted Secret path for Git-managed provider credentials
- `demo-data/` contains the committed synthetic demo bundle plus `manifest.json`

Demo-data notes:

- `demo-data/sources/` contains Finnish-shaped public mock exports for finance sources
- `demo-data/canonical/` contains the current supported seed CSVs used by `seed-demo-data`
- `.samples/` stays local-only and is not part of the public bundle

Useful commands:

```bash
make demo-generate
make demo-seed
docker compose -f infra/examples/compose.yaml --profile worker run --rm \
  -v "$(pwd)/infra/examples/demo-data:/demo-data:ro" \
  worker seed-demo-data --input-dir /demo-data
```
