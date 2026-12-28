"""Local telemetry: the application itself watches for real changes during an exercise.

It replaces Wazuh for scenarios that name local rules. The monitor only reads. It learns nothing
from the simulation: an alert exists only because something was found on the disk. Its alerts have
their own rule IDs and the origin "local", so they can never be taken for Wazuh telemetry.
"""

import hashlib
import logging
import os
import socket
import stat
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Literal

from app.database.models import utc_now
from app.schemas.alerts import AlertAgent, AlertDetail, AlertRule, SeverityName

logger = logging.getLogger(__name__)

INDEX = "local"
# Plans leave many seconds between two changes. Quicker changes to one file count as one.
POLL_SECONDS = 0.5
MAX_FILES = 500
MAX_HASHED_BYTES = 1024 * 1024

Change = Literal["added", "modified", "deleted"]


@dataclass(frozen=True)
class LocalRule:
    id: str
    description: str
    severity: SeverityName
    # ATT&CK ID, tactic and technique, as the comparable Wazuh rule has them.
    mitre: tuple[tuple[str, str, str], ...] = ()


FILE_RULES: dict[Change, LocalRule] = {
    "added": LocalRule("local-file-added", "File added to the watched directory.", "low"),
    "modified": LocalRule(
        "local-file-modified",
        "File content changed.",
        "medium",
        (("T1565.001", "Impact", "Stored Data Manipulation"),),
    ),
    "deleted": LocalRule(
        "local-file-deleted",
        "File deleted.",
        "medium",
        (
            ("T1070.004", "Defense Evasion", "File Deletion"),
            ("T1485", "Impact", "Data Destruction"),
        ),
    ),
}
LOCAL_RULE_IDS = frozenset(rule.id for rule in FILE_RULES.values())


class MonitorError(Exception):
    """Something cannot be watched. The message is shown to the user."""


@dataclass(frozen=True)
class LocalAlert:
    id: str
    time: datetime  # when the monitor noticed the change
    rule_id: str
    path: str
    source: dict[str, Any]  # stored unchanged


@dataclass(frozen=True)
class _File:
    identity: tuple[int, int, int]  # inode, modification time and size
    size: int
    sha256: str | None  # none for a large file


class FileMonitor:
    """Reports changes to the regular files directly inside one directory.

    The work is tiny, so it runs on the event loop like the file actions. That way it can never see
    a half-written training file.
    """

    def __init__(self, directory: Path) -> None:
        self._directory = directory
        self._known: dict[str, _File] = {}

    def begin(self) -> None:
        """Remember the current state. Files that exist already are not reported."""
        self._known = {}
        self._known = self._scan()

    def check(self) -> list[LocalAlert]:
        """What changed since the last call."""
        before, now = self._known, self._scan()
        self._known = now
        alerts = []
        for name in sorted(before.keys() | now.keys()):
            old, new = before.get(name), now.get(name)
            if old is None:
                alerts.append(self._alert("added", name, old, new))
            elif new is None:
                alerts.append(self._alert("deleted", name, old, new))
            elif _content(old) != _content(new):
                alerts.append(self._alert("modified", name, old, new))
        return alerts

    def _scan(self) -> dict[str, _File]:
        files: dict[str, _File] = {}
        try:
            directory = os.open(self._directory, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        except OSError as error:
            raise MonitorError("The training directory cannot be watched.") from error
        try:
            names = os.listdir(directory)
            if len(names) > MAX_FILES:
                raise MonitorError(
                    f"The training directory has more than {MAX_FILES} entries. "
                    "Remove the files that do not belong there."
                )
            for name in names:
                try:
                    status = os.stat(name, dir_fd=directory, follow_symlinks=False)
                    if stat.S_ISREG(status.st_mode):
                        files[name] = self._read(name, directory, status)
                except FileNotFoundError:
                    continue  # deleted in this very moment
        except OSError as error:
            raise MonitorError("The training directory cannot be read.") from error
        finally:
            os.close(directory)
        return files

    def _read(self, name: str, directory: int, status: os.stat_result) -> _File:
        identity = (status.st_ino, status.st_mtime_ns, status.st_size)
        known = self._known.get(name)
        if known is not None and known.identity == identity:
            return known
        if status.st_size > MAX_HASHED_BYTES:
            return _File(identity, status.st_size, None)
        try:
            # O_NONBLOCK: never wait if the name became a pipe in the meantime.
            handle = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory)
        except PermissionError:
            return _File(identity, status.st_size, None)
        with os.fdopen(handle, "rb") as file:
            digest = hashlib.sha256(file.read(MAX_HASHED_BYTES)).hexdigest()
        return _File(identity, status.st_size, digest)

    def _alert(self, change: Change, name: str, old: _File | None, new: _File | None) -> LocalAlert:
        rule, now = FILE_RULES[change], utc_now()
        # A file name can contain bytes that are not text.
        path = os.fsencode(self._directory / name).decode("utf-8", "backslashreplace")
        return LocalAlert(
            id=uuid.uuid4().hex,
            time=now,
            rule_id=rule.id,
            path=path,
            source={
                "origin": "local",
                "detected_at": now.isoformat(),
                "host": socket.gethostname(),
                "monitor": "training-directory",
                "severity": rule.severity,
                "rule": {
                    "id": rule.id,
                    "description": rule.description,
                    "mitre": {
                        "id": [item[0] for item in rule.mitre],
                        "tactic": [item[1] for item in rule.mitre],
                        "technique": [item[2] for item in rule.mitre],
                    },
                },
                "file": {
                    "path": path,
                    "change": change,
                    "size_before": old.size if old else None,
                    "size_after": new.size if new else None,
                    "sha256_before": old.sha256 if old else None,
                    "sha256_after": new.sha256 if new else None,
                },
            },
        )


class MonitorSession:
    """Collects the alerts of one exercise. They are kept until ``save`` has worked."""

    def __init__(self, monitor: FileMonitor) -> None:
        self._monitor = monitor
        self._pending: list[LocalAlert] = []
        self._is_complete = True
        self._has_unsaved_state = True
        monitor.begin()

    def check(self) -> None:
        try:
            self._pending += self._monitor.check()
        except MonitorError:
            if self._is_complete:
                logger.exception("Local telemetry has a gap")
                self._is_complete, self._has_unsaved_state = False, True

    def save(self, save: Callable[[list[LocalAlert], bool], None]) -> None:
        if self._pending or self._has_unsaved_state:
            save(self._pending, self._is_complete)
            self._pending, self._has_unsaved_state = [], False


def alert_detail(document_id: str, time: datetime, source: dict[str, Any]) -> AlertDetail:
    """The API form of a stored local alert."""
    rule, file = source["rule"], source["file"]
    return AlertDetail(
        origin="local",
        index=INDEX,
        document_id=document_id,
        alert_id=None,
        timestamp=time,
        severity=source["severity"],
        rule=AlertRule(
            id=rule["id"],
            level=None,
            description=rule["description"],
            groups=[],
            mitre_ids=rule["mitre"]["id"],
            mitre_tactics=rule["mitre"]["tactic"],
            mitre_techniques=rule["mitre"]["technique"],
        ),
        agent=AlertAgent(id=None, name=source["host"], ip=None),
        manager=None,
        decoder=None,
        location=file["path"],
        source_ip=None,
        full_log=None,  # there is no log line, only an observation
        raw=source,
    )


def _content(file: _File) -> object:
    return file.sha256 or file.identity
