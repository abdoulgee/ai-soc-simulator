import json
import logging

from app.core.logging import REDACTED, JsonFormatter, redact


def test_redact_nested_sensitive_keys() -> None:
    data = {
        "url": "https://wazuh.local",
        "Password": "p",
        "headers": [{"Authorization": "Bearer x"}, {"X-Api-Key": "k"}],
    }
    assert redact(data) == {
        "url": "https://wazuh.local",
        "Password": REDACTED,
        "headers": [{"Authorization": REDACTED}, {"X-Api-Key": REDACTED}],
    }


def test_formatter_emits_json_and_redacts_extra() -> None:
    record = logging.makeLogRecord({"msg": "hello", "api_token": "abc123", "port": 1})
    output = JsonFormatter().format(record)
    entry = json.loads(output)
    assert entry["message"] == "hello"
    assert entry["port"] == 1
    assert "abc123" not in output
