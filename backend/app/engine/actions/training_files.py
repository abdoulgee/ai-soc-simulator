"""Small text files in one training directory, for file integrity monitoring.

Every operation goes through a handle on the directory and refuses symbolic links, so it cannot
reach a file elsewhere. The work is tiny and local, so it runs directly on the event loop; that way
it can never overlap with a cleanup.
"""

import os
import stat
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from pathlib import Path
from typing import Annotated, Any

from pydantic import StringConstraints

from app.engine.action_catalog import (
    LOCAL_ENDPOINT,
    ActionDefinition,
    ActionFailed,
    ActionParameters,
)

_HEADER = "AI SOC Simulator training file. It is safe to delete.\n"


class TrainingFileParameters(ActionParameters):
    # A plain word, never a path. The file is called training-<name>.txt.
    name: Annotated[str, StringConstraints(pattern=r"^[a-z0-9]{1,20}(-[a-z0-9]{1,20}){0,2}$")]

    @property
    def file_name(self) -> str:
        return f"training-{self.name}.txt"


class TrainingFiles:
    def __init__(self, directory: Path) -> None:
        self._directory = directory

    @contextmanager
    def _open_directory(self) -> Iterator[int]:
        try:
            handle = os.open(self._directory, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        except OSError as error:
            raise ActionFailed("The training directory cannot be opened.") from error
        try:
            yield handle
        finally:
            os.close(handle)

    async def create(self, parameters: TrainingFileParameters) -> str:
        name = parameters.file_name
        # O_EXCL: an existing file is never overwritten, so cleanup only removes our own files.
        self._write(name, os.O_CREAT | os.O_EXCL, _HEADER + "Status: draft\n")
        return f"Created {name}."

    async def modify(self, parameters: TrainingFileParameters) -> str:
        name = parameters.file_name
        self._write(name, os.O_TRUNC, _HEADER + "Status: changed during the exercise\n")
        return f"Changed {name}."

    async def delete(self, parameters: TrainingFileParameters) -> str:
        name = parameters.file_name
        with self._open_directory() as directory:
            try:
                self._require_regular_file(name, directory)
                os.unlink(name, dir_fd=directory)
            except OSError as error:
                raise ActionFailed(f"{name} could not be deleted.") from error
        return f"Deleted {name}."

    def cleanup(self, created: Sequence[TrainingFileParameters]) -> None:
        left: list[str] = []
        with self._open_directory() as directory:
            for name in sorted({parameters.file_name for parameters in created}):
                try:
                    os.unlink(name, dir_fd=directory)
                except FileNotFoundError:
                    pass
                except OSError:
                    left.append(name)  # and go on with the others
        if left:
            raise ActionFailed(f"{', '.join(left)} could not be removed.")

    def _write(self, name: str, flags: int, content: str) -> None:
        with self._open_directory() as directory:
            try:
                if not flags & os.O_CREAT:
                    self._require_regular_file(name, directory)
                handle = os.open(
                    name, os.O_WRONLY | os.O_NOFOLLOW | flags, mode=0o600, dir_fd=directory
                )
                try:
                    with os.fdopen(handle, "w", encoding="utf-8") as file:
                        file.write(content)
                except OSError:
                    if flags & os.O_CREAT:  # leave no half-written file, for example on a full disk
                        os.unlink(name, dir_fd=directory)
                    raise
            except FileExistsError as error:
                raise ActionFailed(f"{name} already exists. It was not changed.") from error
            except OSError as error:
                raise ActionFailed(f"{name} could not be written.") from error

    @staticmethod
    def _require_regular_file(name: str, directory: int) -> None:
        if not stat.S_ISREG(os.stat(name, dir_fd=directory, follow_symlinks=False).st_mode):
            raise ActionFailed(f"{name} is not a regular file.")

    def actions(self) -> list[ActionDefinition[Any]]:
        def define(verb: str, description: str, run: Any, cleanup: Any, undo: str) -> Any:
            return ActionDefinition(
                id=f"linux.training_file_{verb}",
                description=description,
                parameters=TrainingFileParameters,
                risk_level="low",
                target=LOCAL_ENDPOINT,
                timeout_seconds=5,
                cancellation="Takes effect before or after the file operation, never during it.",
                cleanup_description=undo,
                run=run,
                cleanup=cleanup,
                indicators=lambda p: (str(self._directory / p.file_name),),
            )

        return [
            define("create", "Creates one small text file in the training directory.",
                   self.create, self.cleanup, "The file is deleted."),
            define("modify", "Changes the text of a file created by the exercise.",
                   self.modify, None, "Covered by the file's creation."),
            define("delete", "Deletes a file created by the exercise.",
                   self.delete, None, "Nothing to undo."),
        ]  # fmt: skip
