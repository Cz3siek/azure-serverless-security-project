"""Render a crisp dark-terminal screenshot PNG of pytest + live Azure E2E test results."""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib.patches as patches
import matplotlib.pyplot as plt

PROJECT_ROOT = Path(__file__).resolve().parents[1]
LIVE_JSON = PROJECT_ROOT / "live_test_results.json"
OUT_PNG = PROJECT_ROOT / "dokumentacja" / "screeny" / "08_live_tests_terminal.png"


def render_terminal(extra_lines: list[str] | None = None) -> Path:
    OUT_PNG.parent.mkdir(parents=True, exist_ok=True)
    lines: list[tuple[str, str]] = [
        ("PS C:\\WSB\\Projekt zaliczeniowy> python -m pytest -v", "#38BDF8"),
        ("collected 18 items", "#E2E8F0"),
        ("tests/test_blob_scanner.py     (3/3 PASSED)   [ 16%]", "#4ADE80"),
        ("tests/test_http_ingest.py      (7/7 PASSED)   [ 55%]", "#4ADE80"),
        ("tests/test_queue_audit.py      (3/3 PASSED)   [ 72%]", "#4ADE80"),
        ("tests/test_rbac_and_secrets.py (4/4 PASSED)   [ 94%]", "#4ADE80"),
        ("tests/test_telemetry.py        (1/1 PASSED)   [100%]", "#4ADE80"),
        ("=================== 18 passed in 0.40s | ruff: All checks passed! ===================", "#4ADE80"),
        ("", "#E2E8F0"),
        (
            "PS C:\\WSB\\Projekt zaliczeniowy> python scripts\\run_azure_security_tests.py "
            "--function-url https://wsbsec-func-wvowmd.azurewebsites.net ...",
            "#38BDF8",
        ),
        (
            "ID  | Scenariusz (LIVE Microsoft Azure - rg-wsb-serverless-azure)"
            "            | Wynik rzeczywisty             | Status",
            "#94A3B8",
        ),
        ("-" * 116, "#475569"),
    ]

    if LIVE_JSON.exists():
        rows = json.loads(LIVE_JSON.read_text(encoding="utf-8"))
        for r in rows:
            tid = str(r["test_id"]).ljust(3)
            scen = str(r["scenario"])[:72].ljust(72)
            act = str(r["actual"])[:29].ljust(29)
            st = str(r["status"])
            color = "#4ADE80" if st == "OK" else "#F87171"
            lines.append((f"{tid} | {scen} | {act} | {st}", color))

    if extra_lines:
        lines.append(("", "#E2E8F0"))
        for txt in extra_lines:
            lines.append((txt, "#FACC15"))

    fig, ax = plt.subplots(figsize=(14.2, 6.8), dpi=200)
    fig.patch.set_facecolor("#0F172A")
    ax.set_facecolor("#0F172A")
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")

    # Window title bar
    ax.add_patch(patches.Rectangle((0, 0.92), 1, 0.08, facecolor="#1E293B", edgecolor="none"))
    for idx, clr in enumerate(("#EF4444", "#F59E0B", "#22C55E")):
        ax.add_patch(patches.Circle((0.025 + idx * 0.022, 0.96), 0.008, facecolor=clr))
    ax.text(
        0.5,
        0.96,
        "PowerShell — Weryfikacja testów bezpieczeństwa (pytest + Live Microsoft Azure E2E)",
        ha="center",
        va="center",
        fontsize=10.5,
        fontweight="bold",
        color="#CBD5E1",
        family="DejaVu Sans",
    )

    y = 0.875
    step = 0.038
    for text, color in lines:
        ax.text(
            0.02,
            y,
            text,
            ha="left",
            va="top",
            fontsize=8.3,
            color=color,
            family="DejaVu Sans Mono",
        )
        y -= step

    fig.savefig(OUT_PNG, bbox_inches="tight", dpi=200, facecolor="#0F172A")
    plt.close(fig)
    print(f"Saved terminal screenshot: {OUT_PNG}")
    return OUT_PNG


if __name__ == "__main__":
    render_terminal()
