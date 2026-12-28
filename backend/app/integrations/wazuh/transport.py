"""HTTPS transport shared by the two Wazuh clients: TLS, limits and error translation.

The clients themselves are independent: each has its own address, credentials and login method.
"""

import asyncio
import json
import socket
import ssl
from dataclasses import dataclass, field
from typing import Any, Literal

import httpx

from app.integrations.wazuh.errors import WazuhError, http_error, invalid_response

TIMEOUT = httpx.Timeout(20.0, connect=5.0)
# The limits above restart with every part of a reply, so a slow server needs one for the whole.
TOTAL_TIMEOUT_SECONDS = 40
MAX_RESPONSE_BYTES = 20 * 1024 * 1024

TlsMode = Literal["system", "custom_ca", "pinned", "insecure"]


@dataclass(frozen=True)
class ConnectionConfig:
    host: str
    port: int
    username: str
    password: str = field(repr=False)
    tls_mode: TlsMode
    certificate_pem: str | None = None


def build_ssl_context(mode: TlsMode, certificate_pem: str | None) -> ssl.SSLContext:
    """Verification stays on in every mode except ``insecure``, which the user must select.

    ``pinned`` exists because the Wazuh Manager generates a self-signed certificate that is only
    valid for "localhost". The supplied certificate becomes the only trusted one, so the host name
    does not need to match.
    """
    if mode == "insecure":
        context = ssl.create_default_context()
        context.check_hostname = False
        context.verify_mode = ssl.CERT_NONE
        return context
    if mode == "system":
        return ssl.create_default_context()

    if certificate_pem is None:
        raise ValueError("a certificate is required")
    context = ssl.create_default_context(cadata=certificate_pem)
    # Python 3.13+ also enforces RFC 5280 details that Wazuh's generated certificates omit.
    context.verify_flags &= ~ssl.VERIFY_X509_STRICT
    context.verify_flags |= ssl.VERIFY_X509_PARTIAL_CHAIN
    context.check_hostname = mode != "pinned"
    return context


class WazuhTransport:
    def __init__(self, config: ConnectionConfig) -> None:
        host = f"[{config.host}]" if ":" in config.host else config.host
        self._client = httpx.AsyncClient(
            base_url=f"https://{host}:{config.port}",
            verify=build_ssl_context(config.tls_mode, config.certificate_pem),
            timeout=TIMEOUT,
            # Never send credentials to a proxy or to a redirect target.
            trust_env=False,
            follow_redirects=False,
        )

    async def aclose(self) -> None:
        await self._client.aclose()

    async def request(
        self,
        method: Literal["GET", "POST"],
        path: str,
        *,
        auth: httpx.Auth | None = None,
        headers: dict[str, str] | None = None,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        content = bytearray()
        try:
            async with (
                asyncio.timeout(TOTAL_TIMEOUT_SECONDS),
                self._client.stream(
                    method, path, auth=auth, headers=headers, params=params, json=body
                ) as response,
            ):
                status = response.status_code
                async for chunk in response.aiter_bytes():
                    content += chunk
                    if len(content) > MAX_RESPONSE_BYTES:
                        raise WazuhError(
                            "response_too_large", "Wazuh sent too much data. Narrow the search."
                        )
        except (httpx.TimeoutException, TimeoutError) as error:
            raise WazuhError(
                "timeout", "Wazuh did not respond in time. Check the host, port and firewall."
            ) from error
        except httpx.HTTPError as error:
            raise _network_error(error) from error

        if status != 200:
            raise http_error(status)
        try:
            data = json.loads(content)
        except (ValueError, RecursionError) as error:  # invalid, or nested too deeply
            raise invalid_response() from error
        if not isinstance(data, dict):
            raise invalid_response()
        return data


def _network_error(error: BaseException) -> WazuhError:
    cause: BaseException | None = error
    while cause is not None:
        if isinstance(cause, ssl.SSLCertVerificationError):
            return WazuhError(
                "tls_error",
                "The server's certificate is not trusted: "
                f"{cause.verify_message.rstrip('.')}. Provide the right certificate under TLS.",
            )
        if isinstance(cause, ssl.SSLError):
            return WazuhError(
                "tls_error", "A secure connection failed. Check that this port uses HTTPS."
            )
        if isinstance(cause, socket.gaierror):
            return WazuhError("host_not_found", "The host name could not be found.")
        if isinstance(cause, ConnectionRefusedError):
            return WazuhError(
                "connection_refused",
                "The connection was refused. Check the port and that the Wazuh service is running.",
            )
        cause = cause.__cause__ or cause.__context__
    if "All connection attempts failed" in str(error):
        return WazuhError(
            "connection_refused",
            "The connection was refused. Check the port and that the Wazuh service is running.",
        )
    return WazuhError("connection_failed", "The connection to Wazuh failed.")
