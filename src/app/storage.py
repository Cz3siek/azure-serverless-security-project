"""Azure Blob and Queue Storage gateway using Managed Identity (RBAC, zero shared keys)."""

from __future__ import annotations

import base64
from typing import Protocol


class StorageAccessDeniedError(PermissionError):
    """Raised when Azure Storage denies access due to missing RBAC role or disabled public access."""


class StorageNotFoundError(FileNotFoundError):
    """Raised when a requested blob or container does not exist."""


class StorageGateway(Protocol):
    """Protocol abstracting Azure Blob and Queue operations."""

    def upload_blob(
        self,
        container: str,
        blob_name: str,
        data: bytes,
        metadata: dict[str, str] | None = None,
    ) -> None: ...

    def download_blob(self, container: str, blob_name: str) -> bytes: ...

    def delete_blob(self, container: str, blob_name: str) -> None: ...

    def enqueue_message(self, queue_name: str, payload: str) -> None: ...


class AzureStorageGateway:
    """Production Storage Gateway authenticating strictly via DefaultAzureCredential (RBAC)."""

    def __init__(self, account_name: str) -> None:
        self._blob_url = f"https://{account_name}.blob.core.windows.net"
        self._queue_url = f"https://{account_name}.queue.core.windows.net"
        self._blob_service = None
        self._queue_service = None

    def _credential(self):
        from azure.identity import DefaultAzureCredential

        return DefaultAzureCredential()

    def _get_blob_service(self):
        if self._blob_service is None:
            from azure.storage.blob import BlobServiceClient

            self._blob_service = BlobServiceClient(
                account_url=self._blob_url,
                credential=self._credential(),
            )
        return self._blob_service

    def _get_queue_service(self):
        if self._queue_service is None:
            from azure.storage.queue import QueueServiceClient

            self._queue_service = QueueServiceClient(
                account_url=self._queue_url,
                credential=self._credential(),
            )
        return self._queue_service

    def upload_blob(
        self,
        container: str,
        blob_name: str,
        data: bytes,
        metadata: dict[str, str] | None = None,
    ) -> None:
        from azure.core.exceptions import HttpResponseError

        try:
            client = self._get_blob_service().get_blob_client(container=container, blob=blob_name)
            client.upload_blob(data, overwrite=True, metadata=metadata)
        except HttpResponseError as exc:
            if exc.status_code in (401, 403):
                raise StorageAccessDeniedError(
                    f"Storage denied upload to '{container}/{blob_name}' (HTTP {exc.status_code})."
                ) from exc
            raise

    def download_blob(self, container: str, blob_name: str) -> bytes:
        from azure.core.exceptions import HttpResponseError, ResourceNotFoundError

        try:
            client = self._get_blob_service().get_blob_client(container=container, blob=blob_name)
            return client.download_blob().readall()
        except ResourceNotFoundError as exc:
            raise StorageNotFoundError(f"Blob '{container}/{blob_name}' not found.") from exc
        except HttpResponseError as exc:
            if exc.status_code in (401, 403):
                raise StorageAccessDeniedError(
                    f"Storage denied download of '{container}/{blob_name}' (HTTP {exc.status_code})."
                ) from exc
            raise

    def delete_blob(self, container: str, blob_name: str) -> None:
        from azure.core.exceptions import HttpResponseError, ResourceNotFoundError

        try:
            client = self._get_blob_service().get_blob_client(container=container, blob=blob_name)
            client.delete_blob()
        except ResourceNotFoundError:
            return
        except HttpResponseError as exc:
            if exc.status_code in (401, 403):
                raise StorageAccessDeniedError(
                    f"Storage denied delete of '{container}/{blob_name}' (HTTP {exc.status_code})."
                ) from exc
            raise

    def enqueue_message(self, queue_name: str, payload: str) -> None:
        from azure.core.exceptions import HttpResponseError

        try:
            queue_client = self._get_queue_service().get_queue_client(queue_name)
            # Azure Functions Queue Trigger expects Base64-encoded UTF-8 queue messages by default.
            encoded = base64.b64encode(payload.encode("utf-8")).decode("ascii")
            queue_client.send_message(encoded)
        except HttpResponseError as exc:
            if exc.status_code in (401, 403):
                raise StorageAccessDeniedError(
                    f"Storage denied enqueue to '{queue_name}' (HTTP {exc.status_code})."
                ) from exc
            raise
