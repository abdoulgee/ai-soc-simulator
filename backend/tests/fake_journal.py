"""Stands in for journalctl, so that no test reads the journal of this computer."""

import json
import stat
import sys
import time
from pathlib import Path
from typing import Any

_PROGRAM = """#!{python}
import json, sys, pathlib
arguments = sys.argv[1:]
lines = pathlib.Path({entries!r}).read_text().splitlines()
entries = [json.loads(line) for line in lines]
after = [a.partition("=")[2] for a in arguments if a.startswith("--after-cursor=")]
if after:
    position = [e["__CURSOR"] for e in entries].index(after[0])
    units = [a.partition("=")[2] for a in arguments if a.startswith("_SYSTEMD_UNIT=")]
    entries = [
        e for e in entries[position + 1:] if e["_UID"] == "0" and e["_SYSTEMD_UNIT"] in units
    ]
else:
    entries = [e for e in entries if e["_UID"] == "0"][-1:]
for entry in entries:
    print(json.dumps(entry))
"""


class FakeJournal:
    def __init__(self, directory: Path) -> None:
        self.program = directory / "journalctl"
        self._entries = directory / "entries"
        self._entries.touch()
        self._count = 0
        self.replace_program(_PROGRAM.format(python=sys.executable, entries=str(self._entries)))

    def replace_program(self, text: str) -> None:
        self.program.write_text(text)
        self.program.chmod(stat.S_IRWXU)

    def add(
        self,
        message: Any,
        *,
        seconds: float = 0,
        unit: str = "sshd.service",
        uid: str = "0",
    ) -> None:
        self._count += 1
        entry = {
            "__CURSOR": f"s=1;i={self._count}",
            "__REALTIME_TIMESTAMP": str(int((time.time() + seconds) * 1e6)),
            "MESSAGE": message,
            "_SYSTEMD_UNIT": unit,
            "_PID": "77",
            "_UID": uid,
        }
        with self._entries.open("a") as file:
            file.write(json.dumps(entry) + "\n")

    def attempt(self, user: str, source: str = "127.0.0.1", **changes: Any) -> None:
        self.add(f"Invalid user {user} from {source} port 40000", **changes)
