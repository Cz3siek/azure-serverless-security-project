"""Authentication, RBAC role verification, HMAC message signing, and content security scanning."""

from __future__ import annotations

import base64
import binascii
import hashlib
import hmac
import json
import re
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from app.config import (
    API_CLIENT_SECRET_NAME,
    MAX_DOCUMENT_BYTES,
    QUARANTINE_CONTAINER,
    VERIFIED_CONTAINER,
    AppSettings,
)
from app.models import ScanResult
from app.secrets import SecretProvider

SECURITY_RESPONSE_HEADERS: dict[str, str] = {
    "Content-Type": "application/json; charset=utf-8",
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Cache-Control": "no-store",
    "Strict-Transport-Security": "max-age=31536000; includeSubDomains",
    "Referrer-Policy": "no-referrer",
}

EXECUTABLE_SIGNATURES: tuple[tuple[bytes, str], ...] = (
    (b"MZ", "executable_magic_bytes"),
    (b"\x7fELF", "executable_magic_bytes"),
    (b"#!", "executable_shebang"),
    (b"\xca\xfe\xba\xbe", "executable_magic_bytes"),
)

SUSPICIOUS_TEXT_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"<\s*script\b", re.IGNORECASE), "suspicious_script_pattern"),
    (re.compile(r"javascript\s*:", re.IGNORECASE), "suspicious_script_pattern"),
    (re.compile(r"\bon(?:error|load|click)\s*=", re.IGNORECASE), "suspicious_script_pattern"),
    (re.compile(r"\b(?:drop\s+table|union\s+select)\b", re.IGNORECASE), "suspicious_sql_pattern"),
)


@dataclass(frozen=True)
class AuthResult:
    """Outcome of request authentication and authorization."""

    authenticated: bool
    authorized: bool
    principal_id: str | None
    roles: tuple[str, ...]
    auth_method: str
    error_code: str | None = None


class Authenticator:
    """Validates Microsoft Entra ID Easy Auth principals or Key Vault-backed API keys."""

    def __init__(self, secrets: SecretProvider, settings: AppSettings) -> None:
        self._secrets = secrets
        self._settings = settings

    @staticmethod
    def _normalize_headers(headers: Mapping[str, str]) -> dict[str, str]:
        return {k.lower(): v.strip() for k, v in headers.items() if v is not None}

    def authenticate(self, headers: Mapping[str, str]) -> AuthResult:
        """Authenticate caller via Entra ID Easy Auth header or Key Vault API key."""
        normalized = self._normalize_headers(headers)

        entra_header = normalized.get("x-ms-client-principal")
        if entra_header:
            return self._authenticate_entra_principal(entra_header)

        api_key = normalized.get("x-api-key")
        if not api_key:
            auth_header = normalized.get("authorization", "")
            if auth_header.lower().startswith("bearer "):
                api_key = auth_header[7:].strip()

        if api_key:
            return self._authenticate_api_key(api_key)

        return AuthResult(
            authenticated=False,
            authorized=False,
            principal_id=None,
            roles=(),
            auth_method="none",
            error_code="missing_credentials",
        )

    def _authenticate_entra_principal(self, encoded_header: str) -> AuthResult:
        try:
            raw = base64.b64decode(encoded_header, validate=True)
            principal = json.loads(raw.decode("utf-8"))
        except (binascii.Error, UnicodeDecodeError, json.JSONDecodeError):
            return AuthResult(
                authenticated=False,
                authorized=False,
                principal_id=None,
                roles=(),
                auth_method="entra_id",
                error_code="invalid_entra_principal",
            )

        user_id = principal.get("userDetails") or principal.get("userId")
        if not user_id or not isinstance(user_id, str):
            return AuthResult(
                authenticated=False,
                authorized=False,
                principal_id=None,
                roles=(),
                auth_method="entra_id",
                error_code="missing_principal_identity",
            )

        roles = self._extract_roles(principal)
        if self._settings.enforce_entra_roles and self._settings.required_app_role not in roles:
            return AuthResult(
                authenticated=True,
                authorized=False,
                principal_id=user_id,
                roles=roles,
                auth_method="entra_id",
                error_code="missing_required_role",
            )

        return AuthResult(
            authenticated=True,
            authorized=True,
            principal_id=user_id,
            roles=roles,
            auth_method="entra_id",
        )

    @staticmethod
    def _extract_roles(principal: dict[str, Any]) -> tuple[str, ...]:
        roles: list[str] = []
        for claim in principal.get("claims", []):
            if not isinstance(claim, dict):
                continue
            claim_type = str(claim.get("typ", "")).lower()
            if claim_type in ("roles", "role", "http://schemas.microsoft.com/ws/2008/06/identity/claims/role"):
                val = claim.get("val")
                if isinstance(val, str) and val:
                    roles.append(val)
        for role in principal.get("userRoles", []):
            if isinstance(role, str) and role:
                roles.append(role)
        return tuple(dict.fromkeys(roles))

    def _authenticate_api_key(self, provided_key: str) -> AuthResult:
        expected_key = self._secrets.get_secret(API_CLIENT_SECRET_NAME)
        if not hmac.compare_digest(provided_key.encode("utf-8"), expected_key.encode("utf-8")):
            return AuthResult(
                authenticated=False,
                authorized=False,
                principal_id=None,
                roles=(),
                auth_method="api_key",
                error_code="invalid_api_key",
            )

        return AuthResult(
            authenticated=True,
            authorized=True,
            principal_id="service-api-client",
            roles=(self._settings.required_app_role,),
            auth_method="api_key",
        )


class MessageSigner:
    """Computes and verifies HMAC-SHA256 signatures over canonical queue messages."""

    @staticmethod
    def _canonical_bytes(payload: Mapping[str, Any]) -> bytes:
        return json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")

    def sign(self, payload: Mapping[str, Any], secret: str) -> str:
        """Create hex-encoded HMAC-SHA256 digest for a payload dictionary."""
        return hmac.new(
            secret.encode("utf-8"),
            self._canonical_bytes(payload),
            hashlib.sha256,
        ).hexdigest()

    def verify(self, payload: Mapping[str, Any], signature: str, secret: str) -> bool:
        """Verify HMAC-SHA256 signature using constant-time comparison."""
        expected = self.sign(payload, secret)
        return hmac.compare_digest(expected, signature)


class ContentSecurityScanner:
    """Performs lightweight content inspection for Blob Trigger document verification."""

    def scan(self, blob_name: str, data: bytes) -> ScanResult:
        """Inspect blob bytes for empty content, oversize payloads, binary masquerading, or scripts."""
        sha256 = hashlib.sha256(data).hexdigest()
        findings: list[str] = []

        if len(data) == 0:
            findings.append("empty_payload")
        if len(data) > MAX_DOCUMENT_BYTES:
            findings.append("oversized_payload")

        for magic, finding_code in EXECUTABLE_SIGNATURES:
            if data.startswith(magic):
                findings.append(finding_code)
                break

        if not blob_name.lower().endswith(".pdf"):
            decoded = data.decode("utf-8", errors="ignore")
            for pattern, finding_code in SUSPICIOUS_TEXT_PATTERNS:
                if pattern.search(decoded) and finding_code not in findings:
                    findings.append(finding_code)

        if findings:
            return ScanResult(
                blob_name=blob_name,
                is_safe=False,
                destination_container=QUARANTINE_CONTAINER,
                sha256=sha256,
                reason=f"Blocked due to security findings: {', '.join(findings)}",
                findings=findings,
            )

        return ScanResult(
            blob_name=blob_name,
            is_safe=True,
            destination_container=VERIFIED_CONTAINER,
            sha256=sha256,
            reason="Passed content security inspection",
            findings=[],
        )
