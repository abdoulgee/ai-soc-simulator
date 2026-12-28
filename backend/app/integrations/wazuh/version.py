"""Supported Wazuh versions.

Wazuh 5 replaces the ``wazuh-alerts-4.x-*`` indices with a different schema, so it needs its own
adapter. Until that exists it is reported as unsupported.
"""

import re

from app.integrations.wazuh.errors import WazuhError, invalid_response

SUPPORTED_MAJOR = 4


def require_supported(version: object) -> str:
    match = re.match(r"v?(\d+)\.\d+", version) if isinstance(version, str) else None
    if match is None or not isinstance(version, str):
        raise invalid_response()
    if int(match[1]) != SUPPORTED_MAJOR:
        raise WazuhError(
            "unsupported_version",
            f"Wazuh {version[:20]} is not supported. This application works with Wazuh 4.x.",
        )
    return version.removeprefix("v")
