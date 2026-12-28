"""Wazuh failures, each with a code and a message that tells the user what to do."""

from app.core.exceptions import AppError


class WazuhError(AppError):
    """Raised for any failed call to a Wazuh API."""

    status_code = 502


def http_error(status: int) -> WazuhError:
    if status == 401:
        return WazuhError("authentication_failed", "Wazuh rejected the username or password.")
    if status == 403:
        return WazuhError(
            "permission_denied",
            "Wazuh accepted the login but denied access. Check the permissions of this user. "
            "After many failed logins, the Manager also blocks access for a few minutes.",
        )
    if status == 429:
        return WazuhError("rate_limited", "Wazuh is limiting requests. Wait a minute and retry.")
    if status in (400, 404, 405):
        return WazuhError(
            "query_error",
            f"The server did not accept the request (HTTP {status}). Check that the host and port "
            "belong to this Wazuh API.",
        )
    return WazuhError("server_error", f"Wazuh reported an error (HTTP {status}).")


def invalid_response() -> WazuhError:
    return WazuhError(
        "invalid_response",
        "The server answered, but not like this Wazuh API. Check the host and port.",
    )
