"""Interactive Playwright screenshot capture for Azure Portal blades (Topic 6).

Opens a visible Chromium window so the user can authenticate to Azure Portal
(including MFA) directly, then automatically navigates to each required resource
blade and saves crisp 1440x900 PNG screenshots into docs/screenshots/.
"""

from __future__ import annotations

import argparse
import tempfile
import time
from pathlib import Path

from playwright.sync_api import Page, sync_playwright

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SCREENSHOTS_DIR = PROJECT_ROOT / "dokumentacja" / "screeny"


def _wait_for_portal_login(page: Page, timeout_seconds: int = 300) -> None:
    """Wait until the user confirms Azure Portal login in the console."""
    print("\n>>> 1. Zaloguj się na swoje konto Microsoft Azure w otwartym oknie Chromium.", flush=True)
    print(">>> 2. Gdy załaduje się ekran główny Azure Portal, wróć do tej konsoli i naciśnij ENTER.", flush=True)
    input(">>> Naciśnij ENTER, aby rozpocząć automatyczne robienie 8 screenów... ")
    time.sleep(1.0)


def _dismiss_dialogs(page: Page) -> None:
    """Close optional Azure Portal tour / feedback popups if present."""
    for selector in (
        "button[aria-label='Close']",
        "button:has-text('Maybe later')",
        "button:has-text('Może później')",
        "button:has-text('No thanks')",
        "button:has-text('Dismiss')",
    ):
        try:
            btn = page.locator(selector).first
            if btn.is_visible(timeout=500):
                btn.click(timeout=1000)
        except Exception as exc:
            print(f"  Dismiss skip ({selector}): {type(exc).__name__}")


def _capture_blade(page: Page, url: str, filename: str, settle_seconds: float = 9.0) -> Path:
    """Navigate to an Azure Portal blade URL, wait for data to render, and screenshot."""
    print(f"Capturing {filename} ...", flush=True)
    page.goto(url, wait_until="domcontentloaded", timeout=60000)
    time.sleep(settle_seconds)
    _dismiss_dialogs(page)
    time.sleep(1.5)
    out_path = SCREENSHOTS_DIR / filename
    page.screenshot(path=str(out_path), full_page=False)
    print(f"  Saved: {out_path}", flush=True)
    return out_path


def capture_all(
    subscription_id: str,
    resource_group: str,
    function_app: str,
    key_vault: str,
    storage_account: str,
    app_insights: str,
    cdp_url: str = "",
) -> list[Path]:
    """Open headed Chromium (or connect via CDP), wait for login, and capture Azure Portal blades."""
    SCREENSHOTS_DIR.mkdir(parents=True, exist_ok=True)
    base = f"https://portal.azure.com/#resource/subscriptions/{subscription_id}/resourceGroups/{resource_group}"

    blades: list[tuple[str, str, float]] = [
        (
            "01_resource_group.png",
            f"{base}/overview",
            10.0,
        ),
        (
            "02_function_app_functions.png",
            f"{base}/providers/Microsoft.Web/sites/{function_app}/appServices",
            11.0,
        ),
        (
            "03_managed_identity_rbac.png",
            f"{base}/providers/Microsoft.Web/sites/{function_app}/identity",
            10.0,
        ),
        (
            "04_key_vault_rbac_secrets.png",
            f"{base}/providers/Microsoft.KeyVault/vaults/{key_vault}/access_configuration",
            10.0,
        ),
        (
            "04b_key_vault_secrets_list.png",
            f"{base}/providers/Microsoft.KeyVault/vaults/{key_vault}/secrets",
            10.0,
        ),
        (
            "05_storage_security.png",
            f"{base}/providers/Microsoft.Storage/storageAccounts/{storage_account}/configuration",
            10.0,
        ),
        (
            "06_storage_containers.png",
            f"{base}/providers/Microsoft.Storage/storageAccounts/{storage_account}/containersList",
            10.0,
        ),
        (
            "07_app_insights_logs.png",
            f"{base}/providers/Microsoft.Insights/components/{app_insights}/logs",
            12.0,
        ),
    ]

    saved: list[Path] = []
    profile_dir = Path(tempfile.mkdtemp(prefix="pw_azure_portal_"))
    with sync_playwright() as pw:
        if cdp_url:
            browser = pw.chromium.connect_over_cdp(cdp_url)
            context = browser.contexts[0]
            page = context.pages[0] if context.pages else context.new_page()
            if "portal.azure.com" not in page.url:
                page.goto("https://portal.azure.com/#home", wait_until="domcontentloaded", timeout=60000)
        else:
            context = pw.chromium.launch_persistent_context(
                user_data_dir=str(profile_dir),
                headless=False,
                viewport=None,
                args=["--window-size=1440,900", "--window-position=80,50"],
            )
            page = context.pages[0] if context.pages else context.new_page()
            page.goto("https://portal.azure.com/#home", wait_until="domcontentloaded", timeout=60000)
            page.bring_to_front()

        _wait_for_portal_login(page)

        for filename, url, settle in blades:
            saved.append(_capture_blade(page, url, filename, settle_seconds=settle))

        context.close()
    return saved


def main() -> None:
    parser = argparse.ArgumentParser(description="Capture Azure Portal screenshots via Playwright.")
    parser.add_argument("--subscription-id", required=True)
    parser.add_argument("--resource-group", required=True)
    parser.add_argument("--function-app", required=True)
    parser.add_argument("--key-vault", required=True)
    parser.add_argument("--storage-account", required=True)
    parser.add_argument("--app-insights", required=True)
    parser.add_argument("--cdp-url", default="")
    args = parser.parse_args()

    files = capture_all(
        subscription_id=args.subscription_id,
        resource_group=args.resource_group,
        function_app=args.function_app,
        key_vault=args.key_vault,
        storage_account=args.storage_account,
        app_insights=args.app_insights,
        cdp_url=args.cdp_url,
    )
    print(f"\nDone! Captured {len(files)} screenshots.")


if __name__ == "__main__":
    main()
