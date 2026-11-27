"""Application configuration and named security constants."""

from __future__ import annotations

import os
from dataclasses import dataclass

# Storage containers and queue names
INCOMING_CONTAINER = "incoming-documents"
VERIFIED_CONTAINER = "verified-documents"
QUARANTINE_CONTAINER = "quarantine-documents"
AUDIT_CONTAINER = "audit-logs"
PROCESSING_QUEUE = "document-processing"
POISON_QUEUE = "document-processing-poison"

# Azure Key Vault secret names (never values)
HMAC_SECRET_NAME = "document-signing-key"  # noqa: S105 - Key Vault secret identifier, not a secret value
API_CLIENT_SECRET_NAME = "api-client-key"  # noqa: S105 - Key Vault secret identifier, not a secret value

# Validation and security limits
ALLOWED_EXTENSIONS: frozenset[str] = frozenset({".txt", ".json", ".csv", ".pdf", ".md"})
MAX_DOCUMENT_BYTES = 1_048_576  # 1 MiB
MAX_FILENAME_LENGTH = 128
MAX_METADATA_ENTRIES = 10
MAX_METADATA_VALUE_LENGTH = 256
SECRET_CACHE_TTL_SECONDS = 300


@dataclass(frozen=True)
class AppSettings:
    """Runtime settings loaded strictly from environment variables."""

    key_vault_uri: str
    storage_account_name: str
    enforce_entra_roles: bool = True
    required_app_role: str = "Document.Ingest"
    secret_cache_ttl_seconds: int = SECRET_CACHE_TTL_SECONDS

    @classmethod
    def from_env(cls) -> AppSettings:
        """Build settings from environment variables and fail fast if required values are missing."""
        key_vault_uri = os.environ.get("KEY_VAULT_URI", "").strip()
        storage_account_name = os.environ.get(
            "STORAGE_ACCOUNT_NAME",
            os.environ.get("AzureWebJobsStorage__accountName", ""),
        ).strip()

        if not key_vault_uri or not key_vault_uri.startswith("https://"):
            raise ValueError("KEY_VAULT_URI must be configured as an HTTPS Azure Key Vault URL.")
        if not storage_account_name:
            raise ValueError("STORAGE_ACCOUNT_NAME must be configured.")

        enforce_roles = os.environ.get("ENFORCE_ENTRA_ROLES", "true").strip().lower() == "true"
        required_role = os.environ.get("REQUIRED_APP_ROLE", "Document.Ingest").strip()
        return cls(
            key_vault_uri=key_vault_uri,
            storage_account_name=storage_account_name,
            enforce_entra_roles=enforce_roles,
            required_app_role=required_role,
        )
