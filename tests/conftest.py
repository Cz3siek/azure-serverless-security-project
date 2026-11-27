"""Shared test fixtures with RBAC-enforcing in-memory Azure service doubles."""

from __future__ import annotations

import base64
import json
from dataclasses import dataclass, field
from typing import Any

import pytest

from app.config import (
    API_CLIENT_SECRET_NAME,
    AUDIT_CONTAINER,
    HMAC_SECRET_NAME,
    INCOMING_CONTAINER,
    POISON_QUEUE,
    PROCESSING_QUEUE,
    QUARANTINE_CONTAINER,
    VERIFIED_CONTAINER,
    AppSettings,
)
from app.handlers import DocumentWorkflowHandlers
from app.secrets import SecretAccessDeniedError, SecretNotFoundError
from app.security import Authenticator, ContentSecurityScanner, MessageSigner
from app.storage import StorageAccessDeniedError, StorageNotFoundError
from app.telemetry import SecurityTelemetry

TEST_API_KEY = "test-only-api-key-9f86d081884c7d659a2feaa0c55ad015"
TEST_HMAC_KEY = "test-only-hmac-key-4b227777d4dd1fc61c6f884f48641d02"


@dataclass
class FakeKeyVaultProvider:
    """In-memory Key Vault double enforcing RBAC role checks."""

    secrets: dict[str, str] = field(
        default_factory=lambda: {
            API_CLIENT_SECRET_NAME: TEST_API_KEY,
            HMAC_SECRET_NAME: TEST_HMAC_KEY,
        }
    )
    assigned_roles: set[str] = field(default_factory=lambda: {"Key Vault Secrets User"})

    def get_secret(self, name: str) -> str:
        if "Key Vault Secrets User" not in self.assigned_roles:
            raise SecretAccessDeniedError(
                f"Caller lacks 'Key Vault Secrets User' role for secret '{name}'."
            )
        if name not in self.secrets:
            raise SecretNotFoundError(f"Secret '{name}' does not exist in Key Vault.")
        return self.secrets[name]


@dataclass
class FakeStorageGateway:
    """In-memory Azure Storage double enforcing RBAC and private-access rules."""

    blobs: dict[str, dict[str, bytes]] = field(
        default_factory=lambda: {
            INCOMING_CONTAINER: {},
            VERIFIED_CONTAINER: {},
            QUARANTINE_CONTAINER: {},
            AUDIT_CONTAINER: {},
        }
    )
    queues: dict[str, list[str]] = field(
        default_factory=lambda: {
            PROCESSING_QUEUE: [],
            POISON_QUEUE: [],
        }
    )
    assigned_roles: set[str] = field(
        default_factory=lambda: {
            "Storage Blob Data Contributor",
            "Storage Queue Data Contributor",
        }
    )
    allow_blob_public_access: bool = False

    def _require_blob_role(self, action: str) -> None:
        if "Storage Blob Data Contributor" not in self.assigned_roles:
            raise StorageAccessDeniedError(
                f"AuthorizationPermissionMismatch: missing blob RBAC role for {action}."
            )

    def _require_queue_role(self, action: str) -> None:
        if "Storage Queue Data Contributor" not in self.assigned_roles:
            raise StorageAccessDeniedError(
                f"AuthorizationPermissionMismatch: missing queue RBAC role for {action}."
            )

    def anonymous_blob_get(self, container: str, blob_name: str) -> bytes:
        if not self.allow_blob_public_access:
            raise StorageAccessDeniedError(
                "PublicAccessNotPermitted: public anonymous access is disabled on this storage account."
            )
        return self.blobs[container][blob_name]

    def upload_blob(
        self,
        container: str,
        blob_name: str,
        data: bytes,
        metadata: dict[str, str] | None = None,
    ) -> None:
        self._require_blob_role("upload_blob")
        self.blobs.setdefault(container, {})[blob_name] = data

    def download_blob(self, container: str, blob_name: str) -> bytes:
        self._require_blob_role("download_blob")
        if blob_name not in self.blobs.get(container, {}):
            raise StorageNotFoundError(f"Blob '{container}/{blob_name}' not found.")
        return self.blobs[container][blob_name]

    def delete_blob(self, container: str, blob_name: str) -> None:
        self._require_blob_role("delete_blob")
        self.blobs.get(container, {}).pop(blob_name, None)

    def enqueue_message(self, queue_name: str, payload: str) -> None:
        self._require_queue_role("enqueue_message")
        self.queues.setdefault(queue_name, []).append(payload)


class RecordingTelemetry(SecurityTelemetry):
    """Telemetry sink capturing emitted structured events for test assertions."""

    def __init__(self) -> None:
        super().__init__(logger_name="test.security.telemetry")
        self.events: list[dict[str, Any]] = []

    def emit(
        self,
        event_type: str,
        severity: str,
        correlation_id: str,
        message: str,
        details: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        record = super().emit(event_type, severity, correlation_id, message, details)
        self.events.append(record)
        return record


def make_entra_principal_header(
    user_id: str = "oid-mati-001",
    user_details: str = "mati@wsb.edu.pl",
    roles: list[str] | None = None,
) -> str:
    """Encode an Azure App Service / Functions Easy Auth X-MS-CLIENT-PRINCIPAL header."""
    effective_roles = roles if roles is not None else ["Document.Ingest"]
    principal = {
        "auth_typ": "aad",
        "userId": user_id,
        "userDetails": user_details,
        "claims": [
            {"typ": "roles", "val": role} for role in effective_roles
        ],
    }
    return base64.b64encode(json.dumps(principal).encode("utf-8")).decode("ascii")


@pytest.fixture
def settings() -> AppSettings:
    return AppSettings(
        key_vault_uri="https://kv-wsb-sec-demo.vault.azure.net/",
        storage_account_name="stwsbsecdemo",
        enforce_entra_roles=True,
        required_app_role="Document.Ingest",
    )


@pytest.fixture
def fake_kv() -> FakeKeyVaultProvider:
    return FakeKeyVaultProvider()


@pytest.fixture
def fake_storage() -> FakeStorageGateway:
    return FakeStorageGateway()


@pytest.fixture
def telemetry() -> RecordingTelemetry:
    return RecordingTelemetry()


@pytest.fixture
def handlers(
    settings: AppSettings,
    fake_kv: FakeKeyVaultProvider,
    fake_storage: FakeStorageGateway,
    telemetry: RecordingTelemetry,
) -> DocumentWorkflowHandlers:
    return DocumentWorkflowHandlers(
        settings=settings,
        secrets=fake_kv,
        storage=fake_storage,
        authenticator=Authenticator(secrets=fake_kv, settings=settings),
        signer=MessageSigner(),
        scanner=ContentSecurityScanner(),
        telemetry=telemetry,
    )
