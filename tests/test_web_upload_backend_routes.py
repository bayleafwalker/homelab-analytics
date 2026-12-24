"""Every browser upload route must post to a path the API really serves.

The budget and loan-repayment forms once posted to ``/ingest/budgets`` and
``/ingest/loan-repayments``, which the API never had, so each upload was a 404
that no test noticed. This compares the web sources with the live route table.
"""

from __future__ import annotations

import re
from pathlib import Path
from tempfile import TemporaryDirectory

from fastapi import FastAPI
from starlette.routing import Match

from apps.api.app import create_app
from apps.api.routes.ingest_routes import BUILTIN_CONFIGURED_UPLOAD_PATHS
from packages.domains.finance.pipelines.account_transaction_service import (
    AccountTransactionService,
)
from packages.pipelines.upload_detection import _BUILTIN_CSV_TARGETS
from packages.storage.run_metadata import RunMetadataRepository

UPLOAD_DIR = Path(__file__).resolve().parents[1] / "apps/web/frontend/app/upload"

_BACKEND_PATH = re.compile(r'backendPath:\s*"([^"]+)"')
_BACKEND_REQUEST = re.compile(r'backendRequest\(\s*(?:"([^"]+)"|(\w+))')
_UPLOAD_PATH_FIELD = re.compile(r'upload_path:\s*"([^"]+)"')


def _backend_paths(source: str) -> list[str]:
    paths = _BACKEND_PATH.findall(source)
    for literal, identifier in _BACKEND_REQUEST.findall(source):
        if literal:
            paths.append(literal)
            continue
        constant = re.search(rf'const {identifier} = "([^"]+)"', source)
        assert constant, f"cannot resolve the backend path held in {identifier!r}"
        paths.append(constant.group(1))
    return paths


def _serves_post(app: FastAPI, path: str) -> bool:
    scope = {"type": "http", "method": "POST", "path": path, "root_path": "", "headers": []}
    return any(route.matches(scope)[0] is Match.FULL for route in app.routes)


def _upload_routes() -> dict[str, str]:
    return {
        f"/upload/{path.parent.relative_to(UPLOAD_DIR).as_posix()}": path.read_text()
        for path in sorted(UPLOAD_DIR.rglob("route.js"))
    }


def test_every_web_upload_route_posts_to_an_existing_api_route() -> None:
    routes = _upload_routes()
    assert routes
    problems: list[str] = []
    with TemporaryDirectory() as temp_dir:
        app = create_app(
            AccountTransactionService(
                landing_root=Path(temp_dir) / "landing",
                metadata_repository=RunMetadataRepository(Path(temp_dir) / "runs.db"),
            )
        )
        for web_path, source in routes.items():
            backend_paths = _backend_paths(source)
            if not backend_paths:
                problems.append(f"{web_path}: no backend path found in route.js")
            problems += [
                f"{web_path}: POST {path} is not an API route"
                for path in backend_paths
                if not _serves_post(app, path)
            ]
            # /ingest/configured-csv dispatches on this field, so an unknown
            # value fails just like an unknown path.
            problems += [
                f"{web_path}: /ingest/configured-csv does not handle upload_path {field}"
                for field in _UPLOAD_PATH_FIELD.findall(source)
                if field not in BUILTIN_CONFIGURED_UPLOAD_PATHS
            ]

    # Forms and detection results point the browser at these web routes.
    page = (UPLOAD_DIR / "page.js").read_text()
    targets = set(re.findall(r'action="(/upload/[^"]+)"', page))
    targets |= {str(target["upload_path"]) for target in _BUILTIN_CSV_TARGETS}
    problems += [f"{target}: no route.js" for target in sorted(targets - set(routes))]
    assert not problems, "\n".join(problems)
