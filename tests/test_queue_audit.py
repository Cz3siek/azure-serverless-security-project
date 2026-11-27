"""Tests for Queue Trigger audit processor and tamper protection (Scenario T07)."""

from __future__ import annotations

import json

import pytest

from app.config import AUDIT_CONTAINER
from app.handlers import DocumentWorkflowHandlers, MessageValidationError
from app.security import MessageSigner
from tests.conftest import TEST_HMAC_KEY, FakeStorageGateway, RecordingTelemetry


def _build_signed_message(signer: MessageSigner, secret: str) -> str:
    unsigned = {
        "document_id": "doc-12345",
        "blob_name": "doc-12345/report.txt",
        "sha256": "a" * 64,
        "uploaded_by": "mati@wsb.edu.pl",
        "classification": "confidential",
        "correlation_id": "corr-queue-01",
        "timestamp_utc": "2026-11-27T12:00:00Z",
    }
    unsigned["signature"] = signer.sign(unsigned, secret)
    return json.dumps(unsigned)


def test_t07_queue_processor_accepts_valid_signed_message(
    handlers: DocumentWorkflowHandlers,
    fake_storage: FakeStorageGateway,
    telemetry: RecordingTelemetry,
) -> None:
    """Valid HMAC-signed queue message produces an immutable audit blob."""
    raw = _build_signed_message(MessageSigner(), TEST_HMAC_KEY)

    record = handlers.handle_queue_audit(raw)

    assert record.document_id == "doc-12345"
    assert record.signature_verified is True
    assert f"{record.document_id}.audit.json" in fake_storage.blobs[AUDIT_CONTAINER]
    assert any(e["event_type"] == "audit.recorded" for e in telemetry.events)


def test_t07_queue_processor_rejects_tampered_signature_for_poison_queue(
    handlers: DocumentWorkflowHandlers,
    fake_storage: FakeStorageGateway,
    telemetry: RecordingTelemetry,
) -> None:
    """T07: Tampered payload fails HMAC check, logs error, and raises so Functions routes to poison queue."""
    raw = _build_signed_message(MessageSigner(), TEST_HMAC_KEY)
    tampered = json.loads(raw)
    tampered["uploaded_by"] = "attacker@evil.invalid"

    with pytest.raises(MessageValidationError, match="Invalid message signature"):
        handlers.handle_queue_audit(json.dumps(tampered))

    assert len(fake_storage.blobs[AUDIT_CONTAINER]) == 0
    assert any(
        e["event_type"] == "queue.signature_invalid" and e["severity"] == "ERROR"
        for e in telemetry.events
    )


def test_t07_queue_processor_rejects_malformed_json(
    handlers: DocumentWorkflowHandlers,
    telemetry: RecordingTelemetry,
) -> None:
    """T07: Non-JSON queue payload raises MessageValidationError for dead-letter/poison routing."""
    with pytest.raises(MessageValidationError, match="Malformed queue payload"):
        handlers.handle_queue_audit("{corrupted-queue-message")

    assert any(e["event_type"] == "queue.payload_invalid" for e in telemetry.events)
