"""Tests for HTTP ingest and health Azure Functions (Scenarios T01, T02, T03, T05, T10)."""

from __future__ import annotations

import base64
import json

from app.config import INCOMING_CONTAINER, MAX_DOCUMENT_BYTES, PROCESSING_QUEUE
from app.handlers import DocumentWorkflowHandlers
from tests.conftest import (
    TEST_API_KEY,
    FakeStorageGateway,
    RecordingTelemetry,
    make_entra_principal_header,
)


def _encode_payload(filename: str, content: bytes, classification: str = "internal") -> bytes:
    return json.dumps(
        {
            "filename": filename,
            "content_base64": base64.b64encode(content).decode("ascii"),
            "classification": classification,
            "metadata": {"department": "security"},
        }
    ).encode("utf-8")


def test_t01_http_ingest_valid_entra_principal(
    handlers: DocumentWorkflowHandlers,
    fake_storage: FakeStorageGateway,
    telemetry: RecordingTelemetry,
) -> None:
    """T01: Authorized Entra ID caller with valid document receives 201 and triggers storage+queue."""
    headers = {
        "X-MS-CLIENT-PRINCIPAL": make_entra_principal_header(roles=["Document.Ingest"]),
        "X-Correlation-Id": "corr-t01-entra",
    }
    body = _encode_payload("raport_q4.txt", b"Quarterly security metrics: all green.")

    response = handlers.handle_http_ingest(headers, body, "application/json")

    assert response.status_code == 201
    assert response.body["status"] == "accepted"
    assert response.body["correlation_id"] == "corr-t01-entra"
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["Cache-Control"] == "no-store"

    blob_name = response.body["blob_name"]
    assert blob_name in fake_storage.blobs[INCOMING_CONTAINER]
    assert len(fake_storage.queues[PROCESSING_QUEUE]) == 1

    queued_msg = json.loads(fake_storage.queues[PROCESSING_QUEUE][0])
    assert queued_msg["blob_name"] == blob_name
    assert queued_msg["uploaded_by"] == "mati@wsb.edu.pl"
    assert len(queued_msg["signature"]) == 64  # SHA-256 hex digest
    assert any(e["event_type"] == "document.ingested" for e in telemetry.events)


def test_t01_http_ingest_valid_api_key(
    handlers: DocumentWorkflowHandlers,
    fake_storage: FakeStorageGateway,
) -> None:
    """T01 (alt): Valid Key Vault-backed API key is accepted."""
    headers = {"X-Api-Key": TEST_API_KEY}
    body = _encode_payload("notes.md", b"# Security audit notes")

    response = handlers.handle_http_ingest(headers, body, "application/json")

    assert response.status_code == 201
    assert len(fake_storage.blobs[INCOMING_CONTAINER]) == 1


def test_t02_http_ingest_missing_credentials_returns_401(
    handlers: DocumentWorkflowHandlers,
    fake_storage: FakeStorageGateway,
    telemetry: RecordingTelemetry,
) -> None:
    """T02: Request without token or API key is rejected with 401 and logged."""
    body = _encode_payload("report.txt", b"Unauthorized attempt")

    response = handlers.handle_http_ingest({}, body, "application/json")

    assert response.status_code == 401
    assert response.body["error"] == "unauthorized"
    assert len(fake_storage.blobs[INCOMING_CONTAINER]) == 0
    assert len(fake_storage.queues[PROCESSING_QUEUE]) == 0
    assert any(
        e["event_type"] == "auth.failed" and e["severity"] == "WARNING"
        for e in telemetry.events
    )


def test_t03_http_ingest_invalid_api_key_returns_401(
    handlers: DocumentWorkflowHandlers,
    telemetry: RecordingTelemetry,
) -> None:
    """T03: Forged or invalid API key is rejected with 401."""
    headers = {"X-Api-Key": "wrong-forged-key-12345"}
    body = _encode_payload("report.txt", b"Forged key payload")

    response = handlers.handle_http_ingest(headers, body, "application/json")

    assert response.status_code == 401
    assert response.body["error"] == "unauthorized"
    assert any(e["event_type"] == "auth.failed" for e in telemetry.events)


def test_t03_http_ingest_entra_principal_missing_required_role_returns_403(
    handlers: DocumentWorkflowHandlers,
    telemetry: RecordingTelemetry,
) -> None:
    """T03 (RBAC): Authenticated Entra ID user without Document.Ingest role receives 403."""
    headers = {"X-MS-CLIENT-PRINCIPAL": make_entra_principal_header(roles=["Viewer.Only"])}
    body = _encode_payload("report.txt", b"Missing role payload")

    response = handlers.handle_http_ingest(headers, body, "application/json")

    assert response.status_code == 403
    assert response.body["error"] == "forbidden"
    assert any(e["event_type"] == "auth.forbidden" for e in telemetry.events)


def test_t05_http_ingest_rejects_path_traversal_and_bad_extensions(
    handlers: DocumentWorkflowHandlers,
    fake_storage: FakeStorageGateway,
    telemetry: RecordingTelemetry,
) -> None:
    """T05: Path traversal, disallowed extensions, invalid JSON, and oversized payloads return 400."""
    headers = {"X-Api-Key": TEST_API_KEY}

    bad_payloads = [
        _encode_payload("../../etc/passwd.txt", b"traversal"),
        _encode_payload("malware.exe", b"MZ\x90\x00"),
        _encode_payload("empty.txt", b""),
        _encode_payload("huge.txt", b"A" * (MAX_DOCUMENT_BYTES + 1)),
        b"{not-valid-json",
    ]

    for payload in bad_payloads:
        response = handlers.handle_http_ingest(headers, payload, "application/json")
        assert response.status_code == 400
        assert response.body["error"] == "validation_error"

    assert len(fake_storage.blobs[INCOMING_CONTAINER]) == 0
    assert len(fake_storage.queues[PROCESSING_QUEUE]) == 0
    assert sum(1 for e in telemetry.events if e["event_type"] == "input.validation_failed") == 5


def test_t10_http_ingest_rejects_wrong_content_type_and_sets_security_headers(
    handlers: DocumentWorkflowHandlers,
) -> None:
    """T10: Unsupported media type returns 415 with hardened security headers and no stack trace."""
    headers = {"X-Api-Key": TEST_API_KEY}
    response = handlers.handle_http_ingest(headers, b"plain text", "text/plain")

    assert response.status_code == 415
    assert response.headers["X-Frame-Options"] == "DENY"
    assert "Strict-Transport-Security" in response.headers
    assert "traceback" not in json.dumps(response.body).lower()
