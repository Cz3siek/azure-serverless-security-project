"""Tests for Least Privilege RBAC, Storage access denial, Key Vault isolation, and zero secrets in repo (T04, T09)."""

from __future__ import annotations

import base64
import json
import re
from pathlib import Path

import pytest

from app.config import INCOMING_CONTAINER
from app.handlers import DocumentWorkflowHandlers
from app.storage import StorageAccessDeniedError
from tests.conftest import (
    TEST_API_KEY,
    FakeKeyVaultProvider,
    FakeStorageGateway,
    RecordingTelemetry,
)


def test_t04_storage_blocks_anonymous_public_blob_access(
    fake_storage: FakeStorageGateway,
) -> None:
    """T04: Direct anonymous GET on Storage Account blob fails when allowBlobPublicAccess=false."""
    fake_storage.upload_blob(INCOMING_CONTAINER, "secret.txt", b"confidential data")

    with pytest.raises(StorageAccessDeniedError, match="PublicAccessNotPermitted"):
        fake_storage.anonymous_blob_get(INCOMING_CONTAINER, "secret.txt")


def test_t04_storage_blocks_identity_without_blob_rbac_role(
    handlers: DocumentWorkflowHandlers,
    fake_storage: FakeStorageGateway,
    telemetry: RecordingTelemetry,
) -> None:
    """T04: Identity stripped of Storage Blob Data Contributor fails with 503 and logs security error."""
    fake_storage.assigned_roles.discard("Storage Blob Data Contributor")
    body = json.dumps(
        {
            "filename": "doc.txt",
            "content_base64": base64.b64encode(b"hello").decode("ascii"),
        }
    ).encode("utf-8")

    response = handlers.handle_http_ingest({"X-Api-Key": TEST_API_KEY}, body, "application/json")

    assert response.status_code == 503
    assert response.body["error"] == "storage_access_denied"
    assert any(e["event_type"] == "storage.access_denied" for e in telemetry.events)


def test_t09_key_vault_blocks_identity_without_secrets_user_role(
    handlers: DocumentWorkflowHandlers,
    fake_kv: FakeKeyVaultProvider,
    telemetry: RecordingTelemetry,
) -> None:
    """T09: Removing Key Vault Secrets User role blocks health/ingest access without leaking details."""
    fake_kv.assigned_roles.clear()

    health_resp = handlers.handle_http_health({"X-Api-Key": TEST_API_KEY})

    assert health_resp.status_code == 503
    assert health_resp.body["status"] == "degraded"
    assert "test-only" not in json.dumps(health_resp.body)
    assert any(e["event_type"] == "keyvault.access_denied" for e in telemetry.events)


def test_t09_no_hardcoded_azure_secrets_in_source_and_infra() -> None:
    """Static security check: verify zero Azure connection strings or keys exist in src/ and infra/."""
    project_root = Path(__file__).resolve().parents[1]
    secret_patterns = [
        re.compile(r"AccountKey=[A-Za-z0-9+/=]{20,}"),
        re.compile(r"SharedAccessKey=[A-Za-z0-9+/=]{20,}"),
        re.compile(r"InstrumentationKey=[0-9a-fA-F-]{36}"),
        re.compile(r"DefaultEndpointsProtocol=https;AccountName=[^<]"),
    ]

    scanned_files = 0
    for folder in ("src", "infra"):
        target = project_root / folder
        if not target.exists():
            continue
        for file_path in target.rglob("*"):
            if not file_path.is_file() or "__pycache__" in file_path.parts:
                continue
            scanned_files += 1
            text = file_path.read_text(encoding="utf-8", errors="ignore")
            for pattern in secret_patterns:
                assert not pattern.search(text), f"Potential hardcoded secret in {file_path}"

    assert scanned_files > 0
