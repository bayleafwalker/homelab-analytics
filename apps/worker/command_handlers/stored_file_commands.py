"""``check-stored-files``: are the stored files of all imports that count intact?

Exit codes: 0 all are, 1 at least one is not.
"""
from __future__ import annotations

from argparse import Namespace
from typing import TextIO

from apps.worker.serialization import _write_json
from packages.pipelines.stored_files_check import check_stored_files
from packages.shared.settings import AppSettings
from packages.storage.runtime import build_blob_store, build_run_metadata_store


def handle_check_stored_files(
    args: Namespace, settings: AppSettings, output: TextIO, error_output: TextIO
) -> int:
    result = check_stored_files(build_run_metadata_store(settings), build_blob_store(settings))
    _write_json(output, result)
    if result["imports_failed"]:
        error_output.write(
            "Restore these files from a backup, or take the import back if its file is gone "
            f"for good: {', '.join(result['imports_failed'])}\n"
        )
    if result["imports_converted_differently"]:
        error_output.write(
            "The booked rows of these imports differ from what their bank file says now; compare "
            "them with a backup, unless they were imported through a column mapping: "
            f"{', '.join(result['imports_converted_differently'])}\n"
        )
    if result["imports_without_original"]:
        error_output.write(
            "Only the converted copy of these imports is left. They count and can be taken back; "
            "restore the bank file from a backup if there is one: "
            f"{', '.join(result['imports_without_original'])}\n"
        )
    return 0 if result["status"] == "ok" else 1
