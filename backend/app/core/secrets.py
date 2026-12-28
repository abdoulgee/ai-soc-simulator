"""Credential storage, kept apart from the database."""

import json
import logging
import os
import tempfile
import threading
from pathlib import Path
from typing import Literal, Protocol

import keyring
from keyring.errors import KeyringError, PasswordDeleteError

from app.core.config import Settings
from app.core.exceptions import AppError

logger = logging.getLogger(__name__)

KEYRING_SERVICE = "ai-soc-simulator"
StoreKind = Literal["keyring", "file"]


class SecretStoreError(AppError):
    def __init__(self) -> None:
        super().__init__(
            "secret_store_unavailable",
            "The credential store could not be used. If your desktop keyring is locked, "
            "unlock it and try again.",
            503,
        )


class SecretStore(Protocol):
    kind: StoreKind

    def get(self, name: str) -> str | None: ...
    def set(self, name: str, value: str) -> None: ...
    def delete(self, name: str) -> None: ...


class KeyringSecretStore:
    """The desktop keyring (GNOME Keyring, KWallet). Encrypted at rest."""

    kind: StoreKind = "keyring"

    def get(self, name: str) -> str | None:
        try:
            return keyring.get_password(KEYRING_SERVICE, name)
        except KeyringError as error:
            raise self._failure(error) from error

    def set(self, name: str, value: str) -> None:
        try:
            keyring.set_password(KEYRING_SERVICE, name, value)
        except KeyringError as error:
            raise self._failure(error) from error

    def delete(self, name: str) -> None:
        try:
            keyring.delete_password(KEYRING_SERVICE, name)
        except PasswordDeleteError:
            pass  # already absent
        except KeyringError as error:
            raise self._failure(error) from error

    @staticmethod
    def _failure(error: Exception) -> SecretStoreError:
        logger.error("Keyring operation failed: %s", type(error).__name__)
        return SecretStoreError()


class FileSecretStore:
    """Fallback without a keyring: a file only the current user can read. Not encrypted."""

    kind: StoreKind = "file"

    def __init__(self, path: Path) -> None:
        self._path = path
        self._lock = threading.Lock()  # makes "read, change, write" one step

    def get(self, name: str) -> str | None:
        return self._read().get(name)

    def set(self, name: str, value: str) -> None:
        with self._lock:
            self._write(self._read() | {name: value})

    def delete(self, name: str) -> None:
        with self._lock:
            secrets = self._read()
            if secrets.pop(name, None) is not None:
                self._write(secrets)

    def _read(self) -> dict[str, str]:
        try:
            data = json.loads(self._path.read_text(encoding="utf-8"))
            if not isinstance(data, dict):
                raise ValueError("not an object")
        except FileNotFoundError:
            return {}
        except (OSError, ValueError) as error:
            logger.error("Secret file cannot be read: %s", type(error).__name__)
            raise SecretStoreError from error
        return {str(key): str(value) for key, value in data.items()}

    def _write(self, secrets: dict[str, str]) -> None:
        # mkstemp creates the file with mode 0600; the rename makes the update atomic.
        try:
            descriptor, temporary = tempfile.mkstemp(dir=self._path.parent, prefix=".secrets-")
            with os.fdopen(descriptor, "w", encoding="utf-8") as file:
                json.dump(secrets, file)
            os.replace(temporary, self._path)
        except OSError as error:
            logger.error("Secret file cannot be written: %s", type(error).__name__)
            raise SecretStoreError from error


def create_secret_store(settings: Settings) -> SecretStore:
    choice = settings.secret_store
    if choice == "auto":
        choice = "keyring" if _keyring_available() else "file"
        if choice == "file":
            logger.warning(
                "No desktop keyring found; credentials go to an unencrypted private file"
            )
    if choice == "keyring":
        return KeyringSecretStore()
    return FileSecretStore(settings.data_dir / "secrets.json")


def _keyring_available() -> bool:
    # Backends that store plain text or nothing have a priority below 1.
    try:
        return float(keyring.get_keyring().priority) >= 1
    except Exception:  # third-party backends may fail in any way while probing
        logger.warning("Keyring detection failed", exc_info=True)
        return False
