from __future__ import annotations

import logging
import sys
from typing import TextIO

from apps.worker.command_handlers import dispatch_settings_command, dispatch_worker_command
from apps.worker.command_parser import build_parser as _build_parser
from apps.worker.control_plane import _watch_schedule_dispatches
from apps.worker.runtime import (
    build_extension_registry,
    build_pipeline_registries,
    build_service,
    build_worker_runtime,
)
from packages.shared.logging import configure_logging
from packages.shared.settings import AppSettings

__all__ = [
    "_watch_schedule_dispatches",
    "build_extension_registry",
    "build_pipeline_registries",
    "build_service",
    "main",
]


def main(
    argv: list[str] | None = None,
    *,
    stdout: TextIO | None = None,
    stderr: TextIO | None = None,
    settings: AppSettings | None = None,
) -> int:
    output = stdout or sys.stdout
    error_output = stderr or sys.stderr
    parser = _build_parser()
    args = parser.parse_args(argv)
    # ``upgrade-reporting`` is a machine-readable maintenance command: its
    # stdout carries exactly one completion JSON object, so worker/runtime logs
    # go to stderr for this command only. Ordinary commands keep logs on
    # stdout for normal observability.
    if args.command in ("upgrade-reporting", "upgrade-warehouse"):
        configure_logging(stream=error_output)
    else:
        configure_logging()
    logger = logging.getLogger("homelab_analytics.worker")
    resolved_settings = settings or AppSettings.from_env()
    logger.info("worker command starting", extra={"command": args.command})
    try:
        settings_exit_code = dispatch_settings_command(
            args, resolved_settings, output, error_output
        )
    except (FileNotFoundError, KeyError, ValueError) as exc:
        error_output.write(f"{exc}\n")
        return 1
    if settings_exit_code is not None:
        return settings_exit_code
    runtime = build_worker_runtime(
        settings=resolved_settings,
        output=output,
        error_output=error_output,
        logger=logger,
    )

    try:
        exit_code = dispatch_worker_command(args, runtime)
        if exit_code is not None:
            return exit_code
    except (FileNotFoundError, KeyError, ValueError) as exc:
        error_output.write(f"{exc}\n")
        return 1

    error_output.write("Unknown command\n")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
