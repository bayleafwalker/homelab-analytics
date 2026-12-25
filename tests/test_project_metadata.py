import re
import tomllib
import unittest
from pathlib import Path

import duckdb
import yaml

ROOT = Path(__file__).resolve().parents[1]


class ProjectMetadataTests(unittest.TestCase):
    def test_pyproject_declares_console_scripts(self) -> None:
        pyproject = tomllib.loads((ROOT / "pyproject.toml").read_text())

        project = pyproject["project"]
        scripts = project["scripts"]

        self.assertEqual("homelab-analytics", project["name"])
        self.assertIn("homelab-analytics-api", scripts)
        self.assertIn("homelab-analytics-web", scripts)
        self.assertIn("homelab-analytics-worker", scripts)
        self.assertEqual(
            "apps.api.main:main",
            scripts["homelab-analytics-api"],
        )
        self.assertEqual(
            "apps.web.main:main",
            scripts["homelab-analytics-web"],
        )
        self.assertEqual(
            "apps.worker.main:main",
            scripts["homelab-analytics-worker"],
        )

    def test_chart_image_tags_match_published_release_tags(self) -> None:
        # publish-images.yaml tags images with the git ref name (`v<version>`),
        # so the chart must reference that tag or installs fail to pull.
        version = tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]["version"]
        chart = yaml.safe_load((ROOT / "charts" / "homelab-analytics" / "Chart.yaml").read_text())
        values = yaml.safe_load(
            (ROOT / "charts" / "homelab-analytics" / "values.yaml").read_text()
        )
        workflow = (ROOT / ".github" / "workflows" / "publish-images.yaml").read_text()

        self.assertIn(":${{ github.ref_name }}", workflow)
        self.assertEqual(chart["appVersion"], version)
        for key in ("image", "webImage"):
            self.assertEqual(values[key]["tag"], f"v{version}")

    def test_pyproject_uses_setuptools_package_discovery(self) -> None:
        pyproject = tomllib.loads((ROOT / "pyproject.toml").read_text())

        setuptools_config = pyproject["tool"]["setuptools"]
        self.assertIn("packages", setuptools_config)
        self.assertIn("find", setuptools_config["packages"])

    def test_pyproject_declares_runtime_dependencies(self) -> None:
        pyproject = tomllib.loads((ROOT / "pyproject.toml").read_text())

        dependencies = pyproject["project"]["dependencies"]
        self.assertTrue(any(dep.startswith("bcrypt") for dep in dependencies))
        self.assertTrue(any(dep.startswith("boto3") for dep in dependencies))
        self.assertTrue(any(dep.startswith("psycopg") for dep in dependencies))
        self.assertTrue(any(dep.startswith("duckdb") for dep in dependencies))
        self.assertTrue(any(dep.startswith("fastapi") for dep in dependencies))
        self.assertTrue(any(dep.startswith("polars") for dep in dependencies))
        self.assertTrue(any(dep.startswith("pyarrow") for dep in dependencies))
        self.assertTrue(any(dep.startswith("PyJWT") for dep in dependencies))
        self.assertTrue(
            any(dep.startswith("python-multipart") for dep in dependencies)
        )
        self.assertTrue(any(dep.startswith("uvicorn") for dep in dependencies))

    def test_duckdb_runtime_matches_exact_dependency_and_lock(self) -> None:
        # Container/CI pip installs do not consume uv.lock. The declaration must
        # independently constrain them to the same engine as locked development.
        pyproject = tomllib.loads((ROOT / "pyproject.toml").read_text())
        lock = tomllib.loads((ROOT / "uv.lock").read_text())
        declarations = [
            dep for dep in pyproject["project"]["dependencies"] if dep.startswith("duckdb")
        ]
        self.assertEqual(len(declarations), 1)
        pin = re.fullmatch(r"duckdb==([0-9]+\.[0-9]+\.[0-9]+)", declarations[0])
        self.assertIsNotNone(pin, "DuckDB needs an exact version pin for warehouse compatibility")
        assert pin is not None
        pinned_version = pin.group(1)

        locked_engines = [package for package in lock["package"] if package["name"] == "duckdb"]
        self.assertEqual(len(locked_engines), 1)
        self.assertEqual(locked_engines[0]["version"], pinned_version)
        root_package = next(
            package for package in lock["package"] if package["name"] == pyproject["project"]["name"]
        )
        locked_declarations = [
            dependency["specifier"]
            for dependency in root_package["metadata"]["requires-dist"]
            if dependency["name"] == "duckdb"
        ]
        self.assertEqual(locked_declarations, [f"=={pinned_version}"])
        self.assertEqual(duckdb.__version__, pinned_version)

    def test_runtime_bootstrap_files_exist(self) -> None:
        expected_files = [
            "pyproject.toml",
            ".env.example",
            ".dockerignore",
            "infra/docker/Dockerfile",
            "infra/docker/web.Dockerfile",
            "infra/examples/compose.yaml",
            "charts/homelab-analytics/values.runtime-secrets-example.yaml",
            "charts/homelab-analytics/values.oidc-ingress-example.yaml",
            "apps/web/frontend/package.json",
            "infra/examples/secrets/postgres-secret.example.yaml",
            "infra/examples/secrets/postgres-api-secret.example.yaml",
            "infra/examples/secrets/postgres-worker-secret.example.yaml",
            "infra/examples/secrets/postgres-external-secret.example.yaml",
            "infra/examples/secrets/auth-local.env.example",
            "infra/examples/secrets/auth-local-secret.example.yaml",
            "infra/examples/secrets/blob-storage-secret.example.yaml",
            "infra/examples/secrets/oidc-secret.example.yaml",
            "infra/examples/secrets/provider-api-secret.example.yaml",
            "infra/examples/secrets/provider-api-secret.sops.example.yaml",
            "docs/runbooks/operations.md",
            "docs/runbooks/backup-and-restore.md",
        ]

        missing = [path for path in expected_files if not (ROOT / path).is_file()]
        self.assertEqual([], missing, f"Missing files: {missing}")

    def test_dockerignore_excludes_local_runtime_and_test_artifacts(self) -> None:
        content = (ROOT / ".dockerignore").read_text()

        for fragment in [
            ".git",
            ".venv",
            ".mypy_cache",
            ".pytest_cache",
            "tests/",
            "docs/",
            "requirements/",
        ]:
            self.assertIn(fragment, content)

    def test_python_runtime_image_includes_sql_migrations(self) -> None:
        content = (ROOT / "infra" / "docker" / "Dockerfile").read_text()

        self.assertIn("COPY migrations ./migrations", content)

    def test_example_compose_reuses_shared_application_image(self) -> None:
        content = (ROOT / "infra" / "examples" / "compose.yaml").read_text()

        self.assertEqual(2, content.count("image: homelab-analytics:latest"))
        self.assertEqual(1, content.count("image: homelab-analytics-web:latest"))

    def test_frontend_package_declares_nextjs_runtime(self) -> None:
        package_json = yaml.safe_load((ROOT / "apps" / "web" / "frontend" / "package.json").read_text())

        dependencies = package_json["dependencies"]
        self.assertIn("next", dependencies)
        self.assertIn("react", dependencies)
        self.assertIn("react-dom", dependencies)

    def test_example_compose_pins_third_party_images(self) -> None:
        compose = yaml.safe_load((ROOT / "infra" / "examples" / "compose.yaml").read_text())
        move = yaml.safe_load(
            (ROOT / "infra" / "examples" / "compose-move-from-minio.yaml").read_text()
        )

        for image in [
            compose["services"]["postgres"]["image"],
            move["services"]["minio"]["image"].removesuffix("}"),
        ]:
            self.assertRegex(image, r"@sha256:[0-9a-f]{64}$")

    def test_example_compose_needs_no_storage_server(self) -> None:
        compose = yaml.safe_load((ROOT / "infra" / "examples" / "compose.yaml").read_text())

        self.assertEqual({"postgres", "api", "web", "worker"}, set(compose["services"]))
        for service_name in ["api", "worker"]:
            environment = compose["services"][service_name]["environment"]
            self.assertEqual("filesystem", environment["HOMELAB_ANALYTICS_BLOB_BACKEND"])

    def test_example_compose_ports_are_open_on_this_machine_only(self) -> None:
        # The example passwords are public.
        for name in ["compose.yaml", "compose-move-from-minio.yaml"]:
            compose = yaml.safe_load((ROOT / "infra" / "examples" / name).read_text())
            for service in compose["services"].values():
                for port in service.get("ports", []):
                    self.assertTrue(str(port).startswith("127.0.0.1:"), port)

    def test_compose_smoke_starts_the_example_itself(self) -> None:
        makefile = (ROOT / "Makefile").read_text()
        self.assertIn("COMPOSE_SMOKE_PROJECT ?= homelab-analytics-smoke", makefile)
        # No override: a check of a changed copy missed that the example's own
        # image could no longer be pulled.
        self.assertIn(
            "COMPOSE_SMOKE_FILES := --project-name $(COMPOSE_SMOKE_PROJECT) -f $(COMPOSE_FILE)\n",
            makefile,
        )
        smoke_target = makefile.split("compose-smoke:", 1)[1].split("\naudit-deps:", 1)[0]
        self.assertIn("docker compose $(COMPOSE_SMOKE_FILES) pull --ignore-buildable", smoke_target)
        docs = (ROOT / "infra" / "examples" / "README.md").read_text()
        self.assertIn("own named volumes", docs)
        self.assertIn("must be free", docs)

    def test_example_compose_defines_api_and_web_healthchecks(self) -> None:
        content = (ROOT / "infra" / "examples" / "compose.yaml").read_text()

        self.assertIn("http://127.0.0.1:8080/ready", content)
        self.assertIn("http://127.0.0.1:8081/ready", content)
        self.assertGreaterEqual(content.count("healthcheck:"), 3)

    def test_blessed_startup_profiles_match_the_committed_examples(self) -> None:
        expected_fragments = {
            ROOT / ".env.example": [
                "HOMELAB_ANALYTICS_CONTROL_PLANE_BACKEND=sqlite",
                "HOMELAB_ANALYTICS_REPORTING_BACKEND=duckdb",
                "HOMELAB_ANALYTICS_IDENTITY_MODE=disabled",
            ],
            ROOT / "infra" / "examples" / "compose.yaml": [
                "HOMELAB_ANALYTICS_CONTROL_PLANE_BACKEND: postgres",
                "HOMELAB_ANALYTICS_REPORTING_BACKEND: postgres",
                "HOMELAB_ANALYTICS_BLOB_BACKEND: filesystem",
                "HOMELAB_ANALYTICS_IDENTITY_MODE: local_single_user",
            ],
            ROOT / "charts" / "homelab-analytics" / "values.oidc-ingress-example.yaml": [
                "HOMELAB_ANALYTICS_CONTROL_PLANE_BACKEND: postgres",
                "HOMELAB_ANALYTICS_REPORTING_BACKEND: postgres",
                "HOMELAB_ANALYTICS_BLOB_BACKEND: s3",
                "HOMELAB_ANALYTICS_IDENTITY_MODE: oidc",
            ],
        }

        for path, fragments in expected_fragments.items():
            content = path.read_text()
            for fragment in fragments:
                self.assertIn(
                    fragment,
                    content,
                    f"{path} should advertise the blessed profile fragment: {fragment}",
                )

    def test_blessed_startup_profiles_are_documented_consistently(self) -> None:
        expected_fragments = {
            ROOT / "README.md": [
                "three blessed startup stories",
                "Local demo/dev",
                "Single-user homelab",
                "Shared OIDC deployment",
            ],
            ROOT / "docs" / "runbooks" / "configuration.md": [
                "Blessed deployment profiles",
                "Local demo/dev",
                "Single-user homelab",
                "Shared OIDC deployment",
            ],
            ROOT / "docs" / "runbooks" / "operations.md": [
                "Blessed startup stories",
                "shared OIDC profile",
            ],
        }

        for path, fragments in expected_fragments.items():
            content = path.read_text()
            for fragment in fragments:
                self.assertIn(
                    fragment,
                    content,
                    f"{path} should document the blessed startup profile surface: {fragment}",
                )

    def test_examples_do_not_use_legacy_local_auth_mode_value(self) -> None:
        files = [
            ROOT / ".env.example",
            ROOT / "infra" / "examples" / "compose.yaml",
            ROOT / "infra" / "examples" / "secrets" / "auth-local-secret.example.yaml",
            ROOT / "charts" / "homelab-analytics" / "values.yaml",
            ROOT / "charts" / "homelab-analytics" / "values.runtime-secrets-example.yaml",
            ROOT / "charts" / "homelab-analytics" / "values.oidc-ingress-example.yaml",
        ]
        local_auth_mode = re.compile(
            r"HOMELAB_ANALYTICS_AUTH_MODE\s*[:=]\s*['\"]?local['\"]?(?:\s|$)"
        )
        local_identity_mode = re.compile(
            r"HOMELAB_ANALYTICS_IDENTITY_MODE\s*[:=]\s*['\"]?local['\"]?(?:\s|$)"
        )

        for path in files:
            content = path.read_text()
            self.assertIsNone(
                local_auth_mode.search(content),
                f"{path} still uses HOMELAB_ANALYTICS_AUTH_MODE=local; use local_single_user or OIDC defaults.",
            )
            self.assertIsNone(
                local_identity_mode.search(content),
                f"{path} still uses HOMELAB_ANALYTICS_IDENTITY_MODE=local; use local_single_user or OIDC defaults.",
            )

    def test_example_compose_enforces_release_ops_dependency_contract(self) -> None:
        compose = yaml.safe_load((ROOT / "infra" / "examples" / "compose.yaml").read_text())
        services = compose["services"]

        for service_name in ["api", "web", "worker"]:
            service = services[service_name]
            self.assertEqual(
                "service_healthy",
                service["depends_on"]["postgres"]["condition"],
            )
        self.assertEqual(
            "service_healthy",
            services["web"]["depends_on"]["api"]["condition"],
        )

        for service_name, port in [("api", 8080), ("web", 8081)]:
            healthcheck = services[service_name]["healthcheck"]
            self.assertEqual("5s", healthcheck["interval"])
            self.assertEqual("5s", healthcheck["timeout"])
            self.assertEqual(12, healthcheck["retries"])
            self.assertIn(
                f"http://127.0.0.1:{port}/ready",
                " ".join(healthcheck["test"]),
            )

        for service_name in ["api", "web", "worker"]:
            service = services[service_name]
            self.assertEqual(
                [
                    "./secrets/auth-local.env.example",
                    {"path": "./secrets/auth-local.env", "required": False},
                ],
                service["env_file"],
            )
            self.assertEqual(
                "local_single_user",
                service["environment"]["HOMELAB_ANALYTICS_IDENTITY_MODE"],
            )
            self.assertNotIn("HOMELAB_ANALYTICS_AUTH_MODE", service["environment"])
            self.assertNotIn("HOMELAB_ANALYTICS_ENABLE_UNSAFE_ADMIN", service["environment"])

    def test_example_secret_manifests_cover_current_credential_classes(self) -> None:
        examples = [
            ("database", ROOT / "infra" / "examples" / "secrets" / "postgres-secret.example.yaml"),
            ("database", ROOT / "infra" / "examples" / "secrets" / "postgres-api-secret.example.yaml"),
            ("database", ROOT / "infra" / "examples" / "secrets" / "postgres-worker-secret.example.yaml"),
            ("auth-local", ROOT / "infra" / "examples" / "secrets" / "auth-local-secret.example.yaml"),
            ("blob-storage", ROOT / "infra" / "examples" / "secrets" / "blob-storage-secret.example.yaml"),
            ("oidc", ROOT / "infra" / "examples" / "secrets" / "oidc-secret.example.yaml"),
            ("provider-api", ROOT / "infra" / "examples" / "secrets" / "provider-api-secret.example.yaml"),
        ]

        for expected_type, path in examples:
            manifest = yaml.safe_load(path.read_text())
            self.assertEqual("Secret", manifest["kind"])
            self.assertEqual("Opaque", manifest["type"])
            self.assertEqual(
                expected_type,
                manifest["metadata"]["annotations"]["homelab-analytics.example/type"],
            )
            rendered_values = " ".join(str(value) for value in manifest["stringData"].values())
            self.assertIn("replace-me", rendered_values)

    def test_example_external_secret_manifest_exists_for_cluster_managed_path(self) -> None:
        manifest = yaml.safe_load(
            (
                ROOT
                / "infra"
                / "examples"
                / "secrets"
                / "postgres-external-secret.example.yaml"
            ).read_text()
        )

        self.assertEqual("ExternalSecret", manifest["kind"])
        self.assertEqual("external-secrets.io/v1beta1", manifest["apiVersion"])
        self.assertEqual("database", manifest["metadata"]["annotations"]["homelab-analytics.example/type"])
        self.assertEqual("ClusterSecretStore", manifest["spec"]["secretStoreRef"]["kind"])
        self.assertEqual(
            "HOMELAB_ANALYTICS_POSTGRES_DSN",
            manifest["spec"]["data"][0]["secretKey"],
        )

    def test_example_sops_secret_manifest_exists_for_git_managed_path(self) -> None:
        manifest = yaml.safe_load(
            (
                ROOT
                / "infra"
                / "examples"
                / "secrets"
                / "provider-api-secret.sops.example.yaml"
            ).read_text()
        )

        self.assertEqual("Secret", manifest["kind"])
        self.assertEqual("provider-api", manifest["metadata"]["annotations"]["homelab-analytics.example/type"])
        self.assertIn("sops", manifest)
        self.assertEqual("^(data|stringData)$", manifest["sops"]["encrypted_regex"])
        self.assertIn("ENC[AES256_GCM", manifest["stringData"]["PROVIDER_API_TOKEN"])


if __name__ == "__main__":
    unittest.main()
