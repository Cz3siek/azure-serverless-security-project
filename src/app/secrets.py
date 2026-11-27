"""Azure Key Vault secret access abstraction backed by Managed Identity."""

from __future__ import annotations

import time
from typing import Protocol

from app.config import SECRET_CACHE_TTL_SECONDS


class SecretAccessDeniedError(PermissionError):
    """Raised when the caller lacks RBAC permissions to read a Key Vault secret."""


class SecretNotFoundError(KeyError):
    """Raised when the requested secret does not exist in Key Vault."""


class SecretProvider(Protocol):
    """Protocol for secret retrieval to decouple business logic from Azure SDK."""

    def get_secret(self, name: str) -> str:
        """Return secret value by name or raise SecretAccessDeniedError / SecretNotFoundError."""
        ...


class KeyVaultSecretProvider:
    """Azure Key Vault client using DefaultAzureCredential (Managed Identity) with TTL cache."""

    def __init__(
        self,
        vault_url: str,
        cache_ttl_seconds: int = SECRET_CACHE_TTL_SECONDS,
    ) -> None:
        self._vault_url = vault_url
        self._cache_ttl_seconds = cache_ttl_seconds
        self._cache: dict[str, tuple[str, float]] = {}
        self._client = None

    def _get_client(self):
        if self._client is None:
            from azure.identity import DefaultAzureCredential
            from azure.keyvault.secrets import SecretClient

            credential = DefaultAzureCredential()
            self._client = SecretClient(vault_url=self._vault_url, credential=credential)
        return self._client

    def get_secret(self, name: str) -> str:
        """Fetch a secret from Azure Key Vault using Managed Identity and short-lived caching."""
        now = time.monotonic()
        cached = self._cache.get(name)
        if cached is not None and cached[1] > now:
            return cached[0]

        from azure.core.exceptions import HttpResponseError, ResourceNotFoundError

        try:
            secret = self._get_client().get_secret(name)
        except ResourceNotFoundError as exc:
            raise SecretNotFoundError(f"Secret '{name}' not found in Key Vault.") from exc
        except HttpResponseError as exc:
            if exc.status_code in (401, 403):
                raise SecretAccessDeniedError(
                    f"Access denied reading secret '{name}' from Key Vault (HTTP {exc.status_code})."
                ) from exc
            raise

        if not secret.value:
            raise SecretNotFoundError(f"Secret '{name}' has an empty value.")

        self._cache[name] = (secret.value, now + self._cache_ttl_seconds)
        return secret.value
