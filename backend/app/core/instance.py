"""Allows only one running copy of the application for each data directory."""

import fcntl
import logging
import os
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

logger = logging.getLogger(__name__)


class AlreadyRunningError(RuntimeError):
    pass


@contextmanager
def single_instance(data_dir: Path) -> Iterator[None]:
    """Hold the lock of the data directory. The system releases it even after a crash.

    A second copy would take a running exercise for the remains of a crash and close it.
    """
    handle = os.open(data_dir / "instance.lock", os.O_RDWR | os.O_CREAT, 0o600)
    try:
        try:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            message = f"The application is already running with the data directory {data_dir}."
            logger.error(message)
            raise AlreadyRunningError(message) from None
        yield
    finally:
        os.close(handle)
