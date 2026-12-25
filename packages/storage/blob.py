from __future__ import annotations

import fcntl
import os
import threading
import uuid
from collections.abc import Iterator
from contextlib import AbstractContextManager, contextmanager
from pathlib import Path
from typing import Protocol

# Suffix of in-flight filesystem writes. Readers that walk the landing tree
# (backups) skip these: a payload is only visible under its final name once
# fully written.
PARTIAL_WRITE_SUFFIX = ".partial"

_HELD = threading.local()


@contextmanager
def file_lock(path: Path) -> Iterator[None]:
    """Exclusive across processes, re-entrant in a thread, freed if it dies."""
    held = _HELD.__dict__.setdefault("paths", set())
    if path in held:
        yield
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a") as handle:  # Closing the file releases the lock.
        fcntl.flock(handle, fcntl.LOCK_EX)
        held.add(path)
        try:
            yield
        finally:
            held.discard(path)


class BlobStore(Protocol):
    def write_bytes(self, relative_path: str, content: bytes) -> str:
        ...

    def read_bytes(self, locator: str) -> bytes:
        ...

    def locate(self, relative_path: str) -> str:
        """The locator write_bytes returns for this path."""
        ...

    def lock(self) -> AbstractContextManager[None]:
        """Held while account bookings are checked and recorded."""
        ...


class FilesystemBlobStore:
    def __init__(self, root: Path) -> None:
        self.root = root
        self.root.mkdir(parents=True, exist_ok=True)

    def write_bytes(self, relative_path: str, content: bytes) -> str:
        destination = self.root / relative_path
        destination.parent.mkdir(parents=True, exist_ok=True)
        # Without the file's own name, which may already be as long as allowed.
        staging = destination.with_name(f".{uuid.uuid4().hex}{PARTIAL_WRITE_SUFFIX}")
        try:
            staging.write_bytes(content)
            os.replace(staging, destination)
        except BaseException:
            staging.unlink(missing_ok=True)
            raise
        return str(destination)

    def read_bytes(self, locator: str) -> bytes:
        return Path(locator).read_bytes()

    def locate(self, relative_path: str) -> str:
        return str(self.root / relative_path)

    def lock(self) -> AbstractContextManager[None]:
        # Inside the root: it is the one directory every process shares.
        return file_lock(self.root.resolve() / ".account.lock")


class InMemoryBlobStore:
    def __init__(self) -> None:
        self._objects: dict[str, bytes] = {}
        self._lock = threading.RLock()

    def write_bytes(self, relative_path: str, content: bytes) -> str:
        locator = f"memory://{relative_path}"
        self._objects[locator] = content
        return locator

    def read_bytes(self, locator: str) -> bytes:
        return self._objects[locator]

    def locate(self, relative_path: str) -> str:
        return f"memory://{relative_path}"

    @contextmanager
    def lock(self) -> Iterator[None]:
        with self._lock:
            yield
