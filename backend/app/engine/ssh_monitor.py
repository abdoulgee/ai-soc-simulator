"""Local telemetry for SSH: reads what the SSH server of this computer writes to the system journal.

Only entries that arrive during an exercise are read, and only attempts with unknown accounts are
kept. The journal itself records the user and the service behind each entry, and no program can
choose them. So another user's program cannot invent a login attempt.
"""

import asyncio
import json
import os
import re
import signal
import socket
from collections.abc import AsyncIterator, Sequence
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

from app.database.models import utc_now
from app.engine.local_telemetry import SSH_RULES, LocalAlert, LocalRule, MonitorError, new_alert

JOURNALCTL = "/usr/bin/journalctl"
# Written by root, by the service. It is called "sshd" on Fedora and "ssh" on Debian and Ubuntu.
SSH_SERVER = (
    "_UID=0", "_SYSTEMD_UNIT=sshd.service", "+", "_UID=0", "_SYSTEMD_UNIT=ssh.service",
)  # fmt: skip
ANY_SYSTEM_ENTRY = ("_UID=0", "--lines=1")
FIELDS = "MESSAGE,_SYSTEMD_UNIT,_PID"
TIMEOUT_SECONDS = 5
MAX_LINE_BYTES = 1024 * 1024
MAX_ALERTS = 2000  # in one exercise; only a real attack from outside comes near

UNREADABLE = (
    "Your account cannot read the system journal, where the SSH server reports login attempts. "
    "Administrators can, and members of the group systemd-journal."
)

# Like Wazuh rule 5712: this many attempts from one source within this time.
ATTACK_ATTEMPTS = 8
ATTACK_WINDOW = timedelta(seconds=120)

# The account name is chosen by the client and may contain anything, even " from 1.2.3.4". The
# server writes the real address last.
_INVALID_USER = re.compile(r"Invalid user (?P<user>.*) from (?P<ip>\S+)(?: port (?P<port>\d+))?")
_CURSOR = re.compile(r"[A-Za-z0-9=;_-]{1,500}")


@dataclass(frozen=True)
class _Entry:
    cursor: str
    time: datetime
    message: str
    unit: str | None
    pid: str | None


@dataclass(frozen=True)
class _Attempt:
    time: datetime
    user: str
    message: str


class SshMonitor:
    settle_seconds = 1.0  # the journal can be a moment behind the SSH client

    def __init__(self) -> None:
        self._cursor = ""
        self._since = utc_now()
        self._attempts: dict[str, tuple[_Attempt, ...]] = {}  # by source address
        self._alerts = 0

    async def begin(self) -> None:
        """Remember the end of the journal and the time. Nothing older is ever reported."""
        self._since = utc_now()
        async with _journal(ANY_SYSTEM_ENTRY) as entries:
            async for entry in entries:
                self._cursor = entry.cursor
        if not self._cursor:
            raise MonitorError(UNREADABLE)

    async def check(self) -> list[LocalAlert]:
        # Nothing is remembered until everything was read, so a failed check can be repeated.
        cursor, attempts, alerts = self._cursor, dict(self._attempts), list[LocalAlert]()
        async with _journal((f"--after-cursor={cursor}", *SSH_SERVER)) as entries:
            async for entry in entries:
                cursor = entry.cursor
                match = _INVALID_USER.fullmatch(entry.message)
                # The journal has several files, so an entry after the cursor can still be older.
                if match is None or entry.time < self._since:
                    continue
                if self._alerts + len(alerts) >= MAX_ALERTS:
                    raise MonitorError("Too many login attempts arrived to record them all.")
                source = match["ip"]
                attempt = _Attempt(entry.time, match["user"], entry.message)
                alerts.append(_alert(SSH_RULES["attempt"], entry, source, [attempt]))
                recent = (
                    *(a for a in attempts.get(source, ()) if a.time > entry.time - ATTACK_WINDOW),
                    attempt,
                )
                if len(recent) >= ATTACK_ATTEMPTS:
                    alerts.append(_alert(SSH_RULES["attack"], entry, source, recent))
                    recent = ()  # the next alert needs as many new attempts
                attempts[source] = recent
        self._cursor, self._attempts = cursor, attempts
        self._alerts += len(alerts)
        return alerts


def _alert(
    rule: LocalRule,
    entry: _Entry,
    source_ip: str,
    attempts: Sequence[_Attempt],
) -> LocalAlert:
    return new_alert(
        rule,
        entry.time,
        texts=tuple(attempt.message for attempt in attempts),
        monitor="ssh-server-journal",
        observation={
            "ssh": {
                "source_ip": source_ip,
                "accounts": [attempt.user for attempt in attempts],
                "attempts": len(attempts),
            },
            "journal": {
                "unit": entry.unit,
                "pid": entry.pid,
                "messages": [attempt.message for attempt in attempts],
            },
        },
        host=socket.gethostname(),
    )


@asynccontextmanager
async def _journal(arguments: tuple[str, ...]) -> AsyncIterator[AsyncIterator[_Entry]]:
    """Runs the fixed journal reader. It only reads, and gets nothing that a person or AI wrote."""
    command = (
        JOURNALCTL,
        "--quiet",
        "--no-pager",
        "--boot",  # a wrong clock at an earlier start could make old entries look new
        "--output=json",
        f"--output-fields={FIELDS}",
    )
    try:
        process = await asyncio.create_subprocess_exec(
            *command,
            *arguments,
            stdin=asyncio.subprocess.DEVNULL,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.DEVNULL,
            env={"PATH": "/usr/bin:/bin", "LANG": "C"},
            start_new_session=True,
            limit=MAX_LINE_BYTES,
        )
    except OSError as error:
        raise MonitorError("This computer has no system journal that can be read.") from error
    try:
        async with asyncio.timeout(TIMEOUT_SECONDS):
            assert process.stdout is not None  # noqa: S101
            yield _entries(process.stdout)
            if await process.wait() != 0:
                raise MonitorError(UNREADABLE)
    except TimeoutError as error:
        raise MonitorError("Reading the system journal took too long.") from error
    except (ValueError, KeyError, TypeError) as error:
        raise MonitorError("The system journal has an unexpected format.") from error
    finally:
        if process.returncode is None:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            await process.wait()


async def _entries(output: asyncio.StreamReader) -> AsyncIterator[_Entry]:
    async for line in output:
        data = json.loads(line)
        cursor = data.get("__CURSOR") if isinstance(data, dict) else None
        if not isinstance(cursor, str) or not _CURSOR.fullmatch(cursor):
            raise ValueError("unexpected journal entry")
        yield _Entry(
            cursor=cursor,
            time=datetime.fromtimestamp(int(data["__REALTIME_TIMESTAMP"]) / 1e6, UTC),
            message=_text(data.get("MESSAGE")) or "",
            unit=_text(data.get("_SYSTEMD_UNIT")),
            pid=_text(data.get("_PID")),
        )


def _text(value: Any) -> str | None:
    """The journal gives a list of bytes for text with unusual characters."""
    if isinstance(value, list):
        return bytes(value).decode("utf-8", "backslashreplace")
    return value if isinstance(value, str) else None
