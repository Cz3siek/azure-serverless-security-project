"""Tests for Application Insights structured telemetry and secret redaction (Scenario T08)."""

from __future__ import annotations

import json

from tests.conftest import TEST_API_KEY, RecordingTelemetry


def test_t08_telemetry_emits_structured_event_and_redacts_secrets(
    telemetry: RecordingTelemetry,
) -> None:
    """T08: Telemetry logs correlation_id and redacts sensitive fields before shipping to App Insights."""
    record = telemetry.emit(
        event_type="auth.failed",
        severity="WARNING",
        correlation_id="corr-redact-01",
        message="Authentication failed for incoming request",
        details={
            "x_api_key": TEST_API_KEY,
            "authorization": "Bearer super-secret-jwt-token",
            "client_ip": "203.0.113.10",
            "reason": "invalid_key",
        },
    )

    serialized = json.dumps(record)
    assert record["correlation_id"] == "corr-redact-01"
    assert record["details"]["x_api_key"] == "[REDACTED]"
    assert record["details"]["authorization"] == "[REDACTED]"
    assert record["details"]["client_ip"] == "203.0.113.10"
    assert TEST_API_KEY not in serialized
    assert "super-secret-jwt-token" not in serialized
