"""Strict Pydantic v2 boundary models for HTTP, Blob, and Queue contracts."""

from __future__ import annotations

import base64
import binascii
import re
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.config import (
    ALLOWED_EXTENSIONS,
    MAX_DOCUMENT_BYTES,
    MAX_FILENAME_LENGTH,
    MAX_METADATA_ENTRIES,
    MAX_METADATA_VALUE_LENGTH,
)

FILENAME_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")
CONTROL_CHAR_PATTERN = re.compile(r"[\x00-\x1f\x7f]")


class DocumentUploadRequest(BaseModel):
    """Validated HTTP ingestion payload."""

    model_config = ConfigDict(extra="forbid")

    filename: str = Field(..., min_length=3, max_length=MAX_FILENAME_LENGTH)
    content_base64: str = Field(..., min_length=1)
    classification: Literal["public", "internal", "confidential"] = "internal"
    metadata: dict[str, str] = Field(default_factory=dict)

    @field_validator("filename")
    @classmethod
    def validate_filename(cls, value: str) -> str:
        """Prevent path traversal, control characters, and disallowed file extensions."""
        if ".." in value or "/" in value or "\\" in value or "\x00" in value:
            raise ValueError("Filename contains forbidden path traversal or separator characters.")
        if not FILENAME_PATTERN.match(value):
            raise ValueError("Filename contains invalid characters.")
        ext = Path(value).suffix.lower()
        if ext not in ALLOWED_EXTENSIONS:
            raise ValueError(f"File extension '{ext}' is not allowed.")
        return value

    @field_validator("metadata")
    @classmethod
    def validate_metadata(cls, value: dict[str, str]) -> dict[str, str]:
        """Enforce bounded metadata keys and values without control characters."""
        if len(value) > MAX_METADATA_ENTRIES:
            raise ValueError(f"Metadata cannot contain more than {MAX_METADATA_ENTRIES} entries.")
        for key, item in value.items():
            if not re.match(r"^[A-Za-z0-9_-]{1,32}$", key):
                raise ValueError(f"Invalid metadata key '{key}'.")
            if len(item) > MAX_METADATA_VALUE_LENGTH or CONTROL_CHAR_PATTERN.search(item):
                raise ValueError(f"Invalid metadata value for key '{key}'.")
        return value

    def decode_content(self) -> bytes:
        """Decode base64 content strictly and enforce non-empty and max-size boundaries."""
        try:
            decoded = base64.b64decode(self.content_base64, validate=True)
        except (binascii.Error, ValueError) as exc:
            raise ValueError("content_base64 is not valid Base64.") from exc

        if len(decoded) == 0:
            raise ValueError("Document content must not be empty.")
        if len(decoded) > MAX_DOCUMENT_BYTES:
            raise ValueError(f"Document exceeds maximum allowed size of {MAX_DOCUMENT_BYTES} bytes.")
        return decoded


class ProcessingMessage(BaseModel):
    """HMAC-signed message passed through Azure Storage Queue."""

    model_config = ConfigDict(extra="forbid")

    document_id: str = Field(..., min_length=3, max_length=64)
    blob_name: str = Field(..., min_length=3, max_length=256)
    sha256: str = Field(..., pattern=r"^[a-f0-9]{64}$")
    uploaded_by: str = Field(..., min_length=1, max_length=128)
    classification: Literal["public", "internal", "confidential"]
    correlation_id: str = Field(..., min_length=3, max_length=64)
    timestamp_utc: str = Field(..., min_length=10, max_length=40)
    signature: str = Field(..., pattern=r"^[a-f0-9]{64}$")

    def unsigned_payload(self) -> dict[str, str]:
        """Return canonical payload fields covered by HMAC signature."""
        return {
            "document_id": self.document_id,
            "blob_name": self.blob_name,
            "sha256": self.sha256,
            "uploaded_by": self.uploaded_by,
            "classification": self.classification,
            "correlation_id": self.correlation_id,
            "timestamp_utc": self.timestamp_utc,
        }


class ScanResult(BaseModel):
    """Outcome of Blob Trigger security inspection."""

    blob_name: str
    is_safe: bool
    destination_container: str
    sha256: str
    reason: str
    findings: list[str] = Field(default_factory=list)


class AuditRecord(BaseModel):
    """Immutable audit record stored after Queue Trigger processing."""

    document_id: str
    blob_name: str
    sha256: str
    uploaded_by: str
    classification: str
    correlation_id: str
    processed_at_utc: str
    signature_verified: bool
