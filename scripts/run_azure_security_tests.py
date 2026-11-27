"""Live End-to-End Azure security test runner for Topic 6.

Executes positive and negative security scenarios against a deployed Azure Function App
and Storage Account, then saves a Markdown test table + JSON evidence report.

Usage:
    python scripts/run_azure_security_tests.py \
        --function-url https://<app>.azurewebsites.net \
        --function-key <HOST_OR_FUNCTION_KEY> \
        --api-key <KEY_VAULT_API_CLIENT_KEY> \
        --storage-account <STORAGE_ACCOUNT_NAME>
"""

from __future__ import annotations

import argparse
import base64
import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

import requests


@dataclass
class LiveTestOutcome:
    test_id: str
    scenario: str
    expected: str
    actual: str
    status: str


def run_suite(
    function_url: str,
    function_key: str,
    api_key: str,
    storage_account: str,
) -> list[LiveTestOutcome]:
    base = function_url.rstrip("/")
    results: list[LiveTestOutcome] = []
    uploaded_blob_name: str | None = None

    # T01: Valid authorized document upload
    payload = {
        "filename": "live_test_ok.txt",
        "content_base64": base64.b64encode(b"Live Azure E2E verification payload.").decode("ascii"),
        "classification": "internal",
        "metadata": {"source": "e2e-runner"},
    }
    resp = requests.post(
        f"{base}/api/documents",
        params={"code": function_key},
        headers={"X-Api-Key": api_key, "Content-Type": "application/json"},
        json=payload,
        timeout=20,
    )
    if resp.status_code == 201:
        uploaded_blob_name = resp.json().get("blob_name")
    results.append(
        LiveTestOutcome(
            test_id="T01",
            scenario="Poprawne wywołanie funkcji HTTP z prawidłowym kluczem",
            expected="HTTP 201 Created, plik zapisany w incoming-documents",
            actual=f"HTTP {resp.status_code}",
            status="OK" if resp.status_code == 201 else "FAIL",
        )
    )

    # T02: Call without function key or API key
    resp_no_key = requests.post(
        f"{base}/api/documents",
        headers={"Content-Type": "application/json"},
        json=payload,
        timeout=20,
    )
    results.append(
        LiveTestOutcome(
            test_id="T02",
            scenario="Wywołanie funkcji HTTP bez klucza / tokenu",
            expected="HTTP 401 Unauthorized",
            actual=f"HTTP {resp_no_key.status_code}",
            status="OK" if resp_no_key.status_code == 401 else "FAIL",
        )
    )

    # T03: Call with valid function key but invalid API key
    resp_bad_key = requests.post(
        f"{base}/api/documents",
        params={"code": function_key},
        headers={"X-Api-Key": "invalid-forged-key", "Content-Type": "application/json"},
        json=payload,
        timeout=20,
    )
    results.append(
        LiveTestOutcome(
            test_id="T03",
            scenario="Wywołanie funkcji HTTP z błędnym kluczem API",
            expected="HTTP 401 Unauthorized",
            actual=f"HTTP {resp_bad_key.status_code}",
            status="OK" if resp_bad_key.status_code == 401 else "FAIL",
        )
    )

    # T04: Direct anonymous access to Azure Blob Storage
    target_blob = uploaded_blob_name or "nonexistent/test.txt"
    blob_url = f"https://{storage_account}.blob.core.windows.net/incoming-documents/{target_blob}"
    resp_blob = requests.get(blob_url, timeout=20)
    results.append(
        LiveTestOutcome(
            test_id="T04",
            scenario="Próba anonimowego dostępu do Storage Account",
            expected="HTTP 403/404 PublicAccessNotPermitted / ResourceNotFound",
            actual=f"HTTP {resp_blob.status_code}",
            status="OK" if resp_blob.status_code in (403, 404, 409) else "FAIL",
        )
    )

    # T05: Path traversal and disallowed extension
    bad_payload = {
        "filename": "../../etc/passwd.exe",
        "content_base64": base64.b64encode(b"MZ\x90\x00").decode("ascii"),
    }
    resp_bad = requests.post(
        f"{base}/api/documents",
        params={"code": function_key},
        headers={"X-Api-Key": api_key, "Content-Type": "application/json"},
        json=bad_payload,
        timeout=20,
    )
    results.append(
        LiveTestOutcome(
            test_id="T05",
            scenario="Wysłanie błędnych danych (path traversal + .exe)",
            expected="HTTP 400 Bad Request",
            actual=f"HTTP {resp_bad.status_code}",
            status="OK" if resp_bad.status_code == 400 else "FAIL",
        )
    )

    # T06: Upload suspicious payload masquerading as .txt (quarantined asynchronously by Blob Trigger)
    suspicious_payload = {
        "filename": "suspicious_test.txt",
        "content_base64": base64.b64encode(b"MZ\x90\x00FAKE_BINARY").decode("ascii"),
    }
    resp_susp = requests.post(
        f"{base}/api/documents",
        params={"code": function_key},
        headers={"X-Api-Key": api_key, "Content-Type": "application/json"},
        json=suspicious_payload,
        timeout=20,
    )
    results.append(
        LiveTestOutcome(
            test_id="T06",
            scenario="Przesłanie pliku z nagłówkiem MZ jako .txt (kwarantanna Blob Trigger)",
            expected="HTTP 201 i przeniesienie do quarantine-documents przez Blob Trigger",
            actual=f"HTTP {resp_susp.status_code} (zweryfikuj kontener quarantine-documents)",
            status="OK" if resp_susp.status_code == 201 else "FAIL",
        )
    )

    # T09: Health check verifying Key Vault Managed Identity connectivity
    resp_health = requests.get(
        f"{base}/api/health",
        params={"code": function_key},
        headers={"X-Api-Key": api_key},
        timeout=20,
    )
    kv_ok = resp_health.status_code == 200 and resp_health.json().get("key_vault_connected") is True
    results.append(
        LiveTestOutcome(
            test_id="T09",
            scenario="Pobranie sekretu z Key Vault przez Managed Identity (health)",
            expected="HTTP 200, key_vault_connected=true",
            actual=f"HTTP {resp_health.status_code}",
            status="OK" if kv_ok else "FAIL",
        )
    )

    return results


def main() -> None:
    parser = argparse.ArgumentParser(description="Run live Azure security verification tests.")
    parser.add_argument("--function-url", required=True)
    parser.add_argument("--function-key", required=True)
    parser.add_argument("--api-key", required=True)
    parser.add_argument("--storage-account", required=True)
    parser.add_argument("--output-json", default="live_test_results.json")
    args = parser.parse_args()

    outcomes = run_suite(
        function_url=args.function_url,
        function_key=args.function_key,
        api_key=args.api_key,
        storage_account=args.storage_account,
    )

    print("\n| ID | Scenariusz | Oczekiwany wynik | Rzeczywisty wynik | Status |")
    print("|---|---|---|---|---|")
    for item in outcomes:
        print(f"| {item.test_id} | {item.scenario} | {item.expected} | {item.actual} | {item.status} |")

    out_path = Path(args.output_json)
    payload: list[dict[str, Any]] = [asdict(item) for item in outcomes]
    out_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nSaved JSON report to {out_path}")


if __name__ == "__main__":
    main()
