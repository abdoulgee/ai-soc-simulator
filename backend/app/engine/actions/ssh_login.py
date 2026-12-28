"""One SSH login to this computer with an account that does not exist.

The client offers no password, key or agent. The server logs the unknown account name and refuses.
"""

import asyncio
import os
import pwd
import signal
from typing import Annotated

from pydantic import StringConstraints

from app.engine.action_catalog import (
    LOCAL_ENDPOINT,
    ActionDefinition,
    ActionFailed,
    ActionParameters,
)

SSH_CLIENT = "/usr/bin/ssh"
HOST = "127.0.0.1"  # fixed: there is no parameter for another host


class SshLoginParameters(ActionParameters):
    # The prefix marks the entries in system logs as training activity.
    username: Annotated[str, StringConstraints(pattern=r"^training-[a-z0-9]{1,20}$")]


def build_arguments(username: str, port: int) -> list[str]:
    options = {
        "BatchMode": "yes",  # never ask for anything
        "PreferredAuthentications": "none",
        "PubkeyAuthentication": "no",
        "PasswordAuthentication": "no",
        "KbdInteractiveAuthentication": "no",
        "GSSAPIAuthentication": "no",
        "HostbasedAuthentication": "no",
        "IdentityAgent": "none",
        "ProxyCommand": "none",
        "ControlMaster": "no",
        "ControlPath": "none",
        "ConnectionAttempts": "1",
        "ConnectTimeout": "5",
        # Nothing secret is sent, so the user's known hosts are neither needed nor changed.
        "StrictHostKeyChecking": "no",
        "UserKnownHostsFile": "/dev/null",
        "GlobalKnownHostsFile": "/dev/null",
        "LogLevel": "ERROR",
    }
    arguments = [SSH_CLIENT, "-F", "/dev/null", "-n", "-T"]
    for name, value in options.items():
        arguments += ["-o", f"{name}={value}"]
    return [*arguments, "-p", str(port), "-l", username, "--", HOST, "true"]


def ssh_login_action(port: int = 22) -> ActionDefinition[SshLoginParameters]:
    """``port`` exists for tests, which run their own server."""

    async def run(parameters: SshLoginParameters) -> str:
        username = parameters.username
        try:
            pwd.getpwnam(username)
        except KeyError:
            pass
        else:
            raise ActionFailed(
                f"The account {username} exists on this computer, so it is not used."
            )

        try:
            process = await asyncio.create_subprocess_exec(
                *build_arguments(username, port),
                stdin=asyncio.subprocess.DEVNULL,
                stdout=asyncio.subprocess.DEVNULL,
                stderr=asyncio.subprocess.PIPE,
                env={"PATH": "/usr/bin:/bin", "LANG": "C"},
                start_new_session=True,
            )
        except OSError as error:
            raise ActionFailed("The SSH client is not installed.") from error
        try:
            _, stderr = await process.communicate()
        finally:
            await _terminate(process)

        output = stderr.decode(errors="replace")
        if process.returncode == 255 and "Permission denied" in output:
            return f"The SSH server refused the login of {username}."
        if "Connection refused" in output:
            raise ActionFailed("The SSH server on this computer is not accepting connections.")
        if process.returncode == 0:
            raise ActionFailed("The SSH server accepted a login without credentials.")
        raise ActionFailed(
            "The SSH server ended the connection early. It may be blocking repeated logins."
        )

    return ActionDefinition(
        id="linux.ssh_invalid_user_login",
        description=(
            "Tries one SSH login from this computer to itself with an invented account name. "
            "No password or key is sent."
        ),
        parameters=SshLoginParameters,
        risk_level="low",
        target=LOCAL_ENDPOINT,
        timeout_seconds=15,
        cancellation="The SSH client is ended immediately.",
        cleanup_description="Nothing to undo. Log entries remain.",
        run=run,
        indicators=lambda parameters: (parameters.username,),
    )


async def _terminate(process: asyncio.subprocess.Process) -> None:
    if process.returncode is None:
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        await process.wait()
