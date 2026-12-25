"""``copy-s3-files``: copy uploads out of the S3 bucket into the local folder.

Reads the S3 settings whatever the configured blob backend is, and changes
neither the bucket nor the run records. Exit codes: 0 every file is copied and
checked, 1 something is missing (fix it and run again).
"""
from __future__ import annotations

from argparse import Namespace
from typing import TextIO

from botocore.exceptions import BotoCoreError, ClientError

from apps.worker.serialization import _write_json
from packages.shared.settings import AppSettings
from packages.storage.runtime import build_run_metadata_store
from packages.storage.s3_file_move import copy_s3_files


def handle_copy_s3_files(
    args: Namespace, settings: AppSettings, output: TextIO, error_output: TextIO
) -> int:
    if not settings.s3_bucket:
        error_output.write("copy-s3-files requires HOMELAB_ANALYTICS_S3_BUCKET.\n")
        return 1
    try:
        receipt = copy_s3_files(
            bucket=settings.s3_bucket,
            landing_root=settings.landing_root,
            runs=build_run_metadata_store(settings),
            endpoint_url=settings.s3_endpoint_url,
            region_name=settings.s3_region,
            access_key_id=settings.s3_access_key_id,
            secret_access_key=settings.s3_secret_access_key,
        )
    except (BotoCoreError, ClientError) as exc:
        error_output.write(f"copy-s3-files could not read the bucket: {exc}\n")
        return 1
    _write_json(output, {"copy_s3_files": receipt})
    for problem in receipt["problems"]:
        error_output.write(f"{problem}\n")
    return 1 if receipt["problems"] else 0
