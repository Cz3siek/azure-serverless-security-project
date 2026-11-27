"""Azure Functions v2 entry point wiring HTTP, Blob, and Queue triggers.

All secrets are retrieved via System-Assigned Managed Identity from Azure Key Vault,
and all Storage bindings use identity-based RBAC connections (zero shared keys).
"""

from __future__ import annotations

import json
import logging
import os

import azure.functions as func

from app.config import INCOMING_CONTAINER, PROCESSING_QUEUE, AppSettings
from app.handlers import DocumentWorkflowHandlers
from app.secrets import KeyVaultSecretProvider
from app.security import Authenticator, ContentSecurityScanner, MessageSigner
from app.storage import AzureStorageGateway
from app.telemetry import SecurityTelemetry

# Configure OpenTelemetry export to Application Insights when connection string is present
if os.environ.get("APPLICATIONINSIGHTS_CONNECTION_STRING"):
    try:
        from azure.monitor.opentelemetry import configure_azure_monitor

        configure_azure_monitor()
    except Exception as exc:  # pragma: no cover - runtime guard for Azure host
        logging.getLogger(__name__).warning("Azure Monitor init skipped: %s", type(exc).__name__)

app = func.FunctionApp(http_auth_level=func.AuthLevel.FUNCTION)
_HANDLERS: DocumentWorkflowHandlers | None = None


def _get_handlers() -> DocumentWorkflowHandlers:
    """Lazily construct production dependency graph on first Azure Function invocation."""
    global _HANDLERS
    if _HANDLERS is None:
        settings = AppSettings.from_env()
        secrets = KeyVaultSecretProvider(
            vault_url=settings.key_vault_uri,
            cache_ttl_seconds=settings.secret_cache_ttl_seconds,
        )
        storage = AzureStorageGateway(account_name=settings.storage_account_name)
        _HANDLERS = DocumentWorkflowHandlers(
            settings=settings,
            secrets=secrets,
            storage=storage,
            authenticator=Authenticator(secrets=secrets, settings=settings),
            signer=MessageSigner(),
            scanner=ContentSecurityScanner(),
            telemetry=SecurityTelemetry(),
        )
    return _HANDLERS


@app.route(route="documents", methods=["POST"], auth_level=func.AuthLevel.FUNCTION)
def http_ingest_document(req: func.HttpRequest) -> func.HttpResponse:
    """HTTP Trigger: authenticate caller, validate payload, upload to private Blob, enqueue job."""
    result = _get_handlers().handle_http_ingest(
        headers=req.headers,
        body_bytes=req.get_body(),
        content_type=req.headers.get("Content-Type"),
    )
    return func.HttpResponse(
        body=json.dumps(result.body, ensure_ascii=False),
        status_code=result.status_code,
        headers=result.headers,
        mimetype="application/json",
    )


@app.route(route="health", methods=["GET"], auth_level=func.AuthLevel.FUNCTION)
def http_health(req: func.HttpRequest) -> func.HttpResponse:
    """HTTP Trigger: verify caller authentication and Key Vault Managed Identity connectivity."""
    result = _get_handlers().handle_http_health(headers=req.headers)
    return func.HttpResponse(
        body=json.dumps(result.body, ensure_ascii=False),
        status_code=result.status_code,
        headers=result.headers,
        mimetype="application/json",
    )


@app.blob_trigger(
    arg_name="incomingblob",
    path=f"{INCOMING_CONTAINER}/{{name}}",
    connection="AzureWebJobsStorage",
)
def blob_scan_document(incomingblob: func.InputStream) -> None:
    """Blob Trigger: scan newly uploaded blobs and route to verified or quarantine container."""
    raw_name = incomingblob.name or "unknown"
    prefix = f"{INCOMING_CONTAINER}/"
    blob_name = raw_name[len(prefix) :] if raw_name.startswith(prefix) else raw_name
    _get_handlers().handle_blob_scan(
        blob_name=blob_name,
        data=incomingblob.read(),
    )


@app.queue_trigger(
    arg_name="msg",
    queue_name=PROCESSING_QUEUE,
    connection="AzureWebJobsStorage",
)
def queue_audit_processor(msg: func.QueueMessage) -> None:
    """Queue Trigger: verify HMAC signature and write immutable audit log; errors route to poison queue."""
    raw_body = msg.get_body().decode("utf-8")
    _get_handlers().handle_queue_audit(raw_body)
