"""Structured security telemetry emitter for Azure Application Insights."""

from __future__ import annotations

import json
import logging
from datetime import UTC, datetime
from typing import Any

SENSITIVE_KEY_FRAGMENTS: tuple[str, ...] = (
    "key",
    "secret",
    "token",
    "authorization",
    "password",
    "signature",
    "connection",
)


def _redact_mapping(details: dict[str, Any] | None) -> dict[str, Any]:
    """Recursively mask any field whose name looks like a credential or secret."""
    if not details:
        return {}
    sanitized: dict[str, Any] = {}
    for key, value in details.items():
        lowered = key.lower()
        if any(fragment in lowered for fragment in SENSITIVE_KEY_FRAGMENTS):
            sanitized[key] = "[REDACTED]"
        elif isinstance(value, dict):
            sanitized[key] = _redact_mapping(value)
        else:
            sanitized[key] = value
    return sanitized


class SecurityTelemetry:
    """Emits sanitized JSON security events routed to Azure Application Insights."""

    def __init__(self, logger_name: str = "azure.serverless.security") -> None:
        self._logger = logging.getLogger(logger_name)

    def emit(
        self,
        event_type: str,
        severity: str,
        correlation_id: str,
        message: str,
        details: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Log a structured security/audit event with secret redaction and custom dimensions."""
        record: dict[str, Any] = {
            "timestamp_utc": datetime.now(UTC).isoformat().replace("+00:00", "Z"),
            "event_type": event_type,
            "severity": severity.upper(),
            "correlation_id": correlation_id,
            "message": message,
            "details": _redact_mapping(details),
        }

        level = getattr(logging, severity.upper(), logging.INFO)
        # Passing custom_dimensions allows Azure Monitor / Application Insights KQL queries
        # to filter directly on customDimensions.event_type and correlation_id.
        self._logger.log(
            level,
            json.dumps(record, ensure_ascii=False),
            extra={
                "custom_dimensions": {
                    "event_type": event_type,
                    "correlation_id": correlation_id,
                    "severity": record["severity"],
                }
            },
        )
        return record
