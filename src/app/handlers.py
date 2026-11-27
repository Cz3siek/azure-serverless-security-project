"""Orchestration handlers for HTTP, Blob, and Queue Azure Functions."""

from __future__ import annotations

import hashlib
import json
import uuid
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from pydantic import ValidationError

from app.config import (
    AUDIT_CONTAINER,
    HMAC_SECRET_NAME,
    INCOMING_CONTAINER,
    PROCESSING_QUEUE,
    AppSettings,
)
from app.models import AuditRecord, DocumentUploadRequest, ProcessingMessage, ScanResult
from app.secrets import SecretAccessDeniedError, SecretNotFoundError, SecretProvider
from app.security import (
    SECURITY_RESPONSE_HEADERS,
    Authenticator,
    ContentSecurityScanner,
    MessageSigner,
)
from app.storage import StorageAccessDeniedError, StorageGateway
from app.telemetry import SecurityTelemetry


class MessageValidationError(ValueError):
    """Raised when a queue message fails schema or HMAC integrity validation."""


@dataclass(frozen=True)
class HttpResponseData:
    """Framework-agnostic HTTP response structure with security headers."""

    status_code: int
    body: dict[str, Any]
    headers: dict[str, str]


class DocumentWorkflowHandlers:
    """Implements the core serverless pipeline decoupled from Azure Functions bindings."""

    def __init__(
        self,
        settings: AppSettings,
        secrets: SecretProvider,
        storage: StorageGateway,
        authenticator: Authenticator,
        signer: MessageSigner,
        scanner: ContentSecurityScanner,
        telemetry: SecurityTelemetry,
    ) -> None:
        self._settings = settings
        self._secrets = secrets
        self._storage = storage
        self._authenticator = authenticator
        self._signer = signer
        self._scanner = scanner
        self._telemetry = telemetry

    @staticmethod
    def _correlation_id(headers: Mapping[str, str]) -> str:
        for key, value in headers.items():
            if key.lower() == "x-correlation-id" and value.strip():
                return value.strip()[:64]
        return f"corr-{uuid.uuid4().hex[:12]}"

    @staticmethod
    def _response(status_code: int, body: dict[str, Any], correlation_id: str) -> HttpResponseData:
        headers = dict(SECURITY_RESPONSE_HEADERS)
        headers["X-Correlation-Id"] = correlation_id
        return HttpResponseData(status_code=status_code, body=body, headers=headers)

    def handle_http_health(self, headers: Mapping[str, str]) -> HttpResponseData:
        """Verify authenticated caller and Key Vault reachability without exposing secret values."""
        correlation_id = self._correlation_id(headers)
        try:
            auth = self._authenticator.authenticate(headers)
        except (SecretAccessDeniedError, SecretNotFoundError) as exc:
            self._telemetry.emit(
                event_type="keyvault.access_denied",
                severity="ERROR",
                correlation_id=correlation_id,
                message="Key Vault secret access failed during health check.",
                details={"error_class": type(exc).__name__},
            )
            return self._response(
                503,
                {"status": "degraded", "error": "keyvault_unavailable", "correlation_id": correlation_id},
                correlation_id,
            )

        if not auth.authenticated:
            self._telemetry.emit(
                event_type="auth.failed",
                severity="WARNING",
                correlation_id=correlation_id,
                message="Unauthenticated health check request rejected.",
                details={"reason": auth.error_code},
            )
            return self._response(
                401,
                {"error": "unauthorized", "correlation_id": correlation_id},
                correlation_id,
            )

        try:
            _ = self._secrets.get_secret(HMAC_SECRET_NAME)
        except (SecretAccessDeniedError, SecretNotFoundError) as exc:
            self._telemetry.emit(
                event_type="keyvault.access_denied",
                severity="ERROR",
                correlation_id=correlation_id,
                message="Key Vault signing secret unavailable.",
                details={"error_class": type(exc).__name__},
            )
            return self._response(
                503,
                {"status": "degraded", "error": "keyvault_unavailable", "correlation_id": correlation_id},
                correlation_id,
            )

        return self._response(
            200,
            {
                "status": "healthy",
                "principal": auth.principal_id,
                "key_vault_connected": True,
                "correlation_id": correlation_id,
            },
            correlation_id,
        )

    def handle_http_ingest(
        self,
        headers: Mapping[str, str],
        body_bytes: bytes,
        content_type: str | None,
    ) -> HttpResponseData:
        """Authenticate, validate, store document in private Blob, and enqueue HMAC-signed job."""
        correlation_id = self._correlation_id(headers)

        # 1. Authenticate and enforce RBAC role
        try:
            auth = self._authenticator.authenticate(headers)
        except (SecretAccessDeniedError, SecretNotFoundError) as exc:
            self._telemetry.emit(
                event_type="keyvault.access_denied",
                severity="ERROR",
                correlation_id=correlation_id,
                message="Key Vault access denied while validating caller credentials.",
                details={"error_class": type(exc).__name__},
            )
            return self._response(
                503,
                {"error": "keyvault_unavailable", "correlation_id": correlation_id},
                correlation_id,
            )

        if not auth.authenticated:
            self._telemetry.emit(
                event_type="auth.failed",
                severity="WARNING",
                correlation_id=correlation_id,
                message="Rejected unauthenticated document ingest request.",
                details={"auth_method": auth.auth_method, "reason": auth.error_code},
            )
            return self._response(
                401,
                {"error": "unauthorized", "correlation_id": correlation_id},
                correlation_id,
            )

        if not auth.authorized:
            self._telemetry.emit(
                event_type="auth.forbidden",
                severity="WARNING",
                correlation_id=correlation_id,
                message="Caller authenticated but missing required Entra ID application role.",
                details={"principal": auth.principal_id, "roles": list(auth.roles)},
            )
            return self._response(
                403,
                {"error": "forbidden", "correlation_id": correlation_id},
                correlation_id,
            )

        # 2. Enforce strict JSON content type
        if not content_type or "application/json" not in content_type.lower():
            return self._response(
                415,
                {"error": "unsupported_media_type", "correlation_id": correlation_id},
                correlation_id,
            )

        # 3. Validate JSON schema and decoded document bytes
        try:
            raw_json = json.loads(body_bytes.decode("utf-8"))
            request_model = DocumentUploadRequest.model_validate(raw_json)
            document_bytes = request_model.decode_content()
        except (UnicodeDecodeError, json.JSONDecodeError, ValidationError, ValueError) as exc:
            self._telemetry.emit(
                event_type="input.validation_failed",
                severity="WARNING",
                correlation_id=correlation_id,
                message="Document ingest payload failed strict input validation.",
                details={"principal": auth.principal_id, "error_class": type(exc).__name__},
            )
            return self._response(
                400,
                {
                    "error": "validation_error",
                    "message": "Invalid document payload.",
                    "correlation_id": correlation_id,
                },
                correlation_id,
            )

        # 4. Upload to private Blob container and publish HMAC-signed Queue message
        document_id = f"doc-{uuid.uuid4().hex[:12]}"
        blob_name = f"{document_id}/{request_model.filename}"
        sha256 = hashlib.sha256(document_bytes).hexdigest()
        now_utc = datetime.now(UTC).isoformat().replace("+00:00", "Z")

        try:
            signing_secret = self._secrets.get_secret(HMAC_SECRET_NAME)
        except (SecretAccessDeniedError, SecretNotFoundError) as exc:
            self._telemetry.emit(
                event_type="keyvault.access_denied",
                severity="ERROR",
                correlation_id=correlation_id,
                message="Unable to retrieve HMAC signing secret from Key Vault.",
                details={"error_class": type(exc).__name__},
            )
            return self._response(
                503,
                {"error": "keyvault_unavailable", "correlation_id": correlation_id},
                correlation_id,
            )

        unsigned_payload = {
            "document_id": document_id,
            "blob_name": blob_name,
            "sha256": sha256,
            "uploaded_by": auth.principal_id or "unknown",
            "classification": request_model.classification,
            "correlation_id": correlation_id,
            "timestamp_utc": now_utc,
        }
        signature = self._signer.sign(unsigned_payload, signing_secret)
        signed_message = ProcessingMessage(**unsigned_payload, signature=signature)

        try:
            self._storage.upload_blob(
                container=INCOMING_CONTAINER,
                blob_name=blob_name,
                data=document_bytes,
                metadata={
                    "document_id": document_id,
                    "correlation_id": correlation_id,
                    "classification": request_model.classification,
                },
            )
            self._storage.enqueue_message(
                queue_name=PROCESSING_QUEUE,
                payload=signed_message.model_dump_json(),
            )
        except StorageAccessDeniedError as exc:
            self._telemetry.emit(
                event_type="storage.access_denied",
                severity="ERROR",
                correlation_id=correlation_id,
                message="Azure Storage RBAC denied document write or queue publish.",
                details={"error_class": type(exc).__name__, "blob_name": blob_name},
            )
            return self._response(
                503,
                {"error": "storage_access_denied", "correlation_id": correlation_id},
                correlation_id,
            )

        self._telemetry.emit(
            event_type="document.ingested",
            severity="INFO",
            correlation_id=correlation_id,
            message="Document accepted, stored in incoming container, and queued for audit.",
            details={
                "document_id": document_id,
                "blob_name": blob_name,
                "sha256": sha256,
                "principal": auth.principal_id,
                "classification": request_model.classification,
            },
        )
        return self._response(
            201,
            {
                "status": "accepted",
                "document_id": document_id,
                "blob_name": blob_name,
                "sha256": sha256,
                "correlation_id": correlation_id,
            },
            correlation_id,
        )

    def handle_blob_scan(
        self,
        blob_name: str,
        data: bytes,
        correlation_id: str | None = None,
    ) -> ScanResult:
        """Inspect uploaded blob and move it to verified-documents or quarantine-documents."""
        corr_id = correlation_id or f"scan-{uuid.uuid4().hex[:10]}"
        result = self._scanner.scan(blob_name, data)

        self._storage.upload_blob(
            container=result.destination_container,
            blob_name=blob_name,
            data=data,
            metadata={
                "scan_safe": str(result.is_safe).lower(),
                "sha256": result.sha256,
                "correlation_id": corr_id,
            },
        )
        self._storage.delete_blob(INCOMING_CONTAINER, blob_name)

        if result.is_safe:
            self._telemetry.emit(
                event_type="blob.verified",
                severity="INFO",
                correlation_id=corr_id,
                message="Uploaded blob passed security scan and moved to verified container.",
                details={"blob_name": blob_name, "sha256": result.sha256},
            )
        else:
            self._telemetry.emit(
                event_type="blob.quarantined",
                severity="WARNING",
                correlation_id=corr_id,
                message="Suspicious blob quarantined during content inspection.",
                details={
                    "blob_name": blob_name,
                    "sha256": result.sha256,
                    "findings": result.findings,
                },
            )
        return result

    def handle_queue_audit(self, raw_message: str) -> AuditRecord:
        """Verify queue message schema + HMAC signature and persist immutable audit record."""
        try:
            parsed = json.loads(raw_message)
            message = ProcessingMessage.model_validate(parsed)
        except (json.JSONDecodeError, ValidationError) as exc:
            self._telemetry.emit(
                event_type="queue.payload_invalid",
                severity="ERROR",
                correlation_id="queue-unknown",
                message="Malformed queue message rejected for poison-queue routing.",
                details={"error_class": type(exc).__name__},
            )
            raise MessageValidationError("Malformed queue payload.") from exc

        signing_secret = self._secrets.get_secret(HMAC_SECRET_NAME)
        is_valid_sig = self._signer.verify(
            message.unsigned_payload(),
            message.signature,
            signing_secret,
        )
        if not is_valid_sig:
            self._telemetry.emit(
                event_type="queue.signature_invalid",
                severity="ERROR",
                correlation_id=message.correlation_id,
                message="Queue message HMAC verification failed; possible tampering detected.",
                details={"document_id": message.document_id, "blob_name": message.blob_name},
            )
            raise MessageValidationError("Invalid message signature.")

        now_utc = datetime.now(UTC).isoformat().replace("+00:00", "Z")
        record = AuditRecord(
            document_id=message.document_id,
            blob_name=message.blob_name,
            sha256=message.sha256,
            uploaded_by=message.uploaded_by,
            classification=message.classification,
            correlation_id=message.correlation_id,
            processed_at_utc=now_utc,
            signature_verified=True,
        )
        self._storage.upload_blob(
            container=AUDIT_CONTAINER,
            blob_name=f"{record.document_id}.audit.json",
            data=record.model_dump_json(indent=2).encode("utf-8"),
            metadata={"correlation_id": record.correlation_id},
        )
        self._telemetry.emit(
            event_type="audit.recorded",
            severity="INFO",
            correlation_id=record.correlation_id,
            message="Verified queue event recorded in immutable audit container.",
            details={"document_id": record.document_id, "blob_name": record.blob_name},
        )
        return record
