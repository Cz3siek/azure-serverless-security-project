"""Generate high-DPI architecture and data-flow PNG diagrams using matplotlib."""

from __future__ import annotations

from pathlib import Path

import matplotlib.patches as patches
import matplotlib.pyplot as plt

DOCS_DIR = Path(__file__).resolve().parents[1] / "dokumentacja"

# Clean Azure-inspired palette
AZURE_BLUE = "#0078D4"
AZURE_DARK = "#004578"
AZURE_LIGHT = "#EFF6FC"
SLATE_BG = "#F8FAFC"
SLATE_BORDER = "#CBD5E1"
SLATE_TEXT = "#0F172A"
MUTED_TEXT = "#475569"
GREEN_BG = "#ECFDF5"
GREEN_BORDER = "#10B981"
RED_BG = "#FEF2F2"
RED_BORDER = "#EF4444"
AMBER_BG = "#FFFBEB"
AMBER_BORDER = "#F59E0B"
PURPLE_BG = "#F5F3FF"
PURPLE_BORDER = "#7C3AED"


def _box(
    ax: plt.Axes,
    x: float,
    y: float,
    w: float,
    h: float,
    title: str,
    subtitle: str = "",
    facecolor: str = "#FFFFFF",
    edgecolor: str = AZURE_BLUE,
    lw: float = 1.6,
    title_size: float = 9.2,
    sub_size: float = 7.6,
) -> None:
    rect = patches.FancyBboxPatch(
        (x, y),
        w,
        h,
        boxstyle="round,pad=0.008,rounding_size=0.014",
        facecolor=facecolor,
        edgecolor=edgecolor,
        linewidth=lw,
        zorder=3,
    )
    ax.add_patch(rect)
    if subtitle:
        ax.text(
            x + w / 2,
            y + h * 0.68,
            title,
            ha="center",
            va="center",
            fontsize=title_size,
            fontweight="bold",
            color=SLATE_TEXT,
            zorder=4,
        )
        ax.text(
            x + w / 2,
            y + h * 0.30,
            subtitle,
            ha="center",
            va="center",
            fontsize=sub_size,
            color=MUTED_TEXT,
            linespacing=1.25,
            zorder=4,
        )
    else:
        ax.text(
            x + w / 2,
            y + h / 2,
            title,
            ha="center",
            va="center",
            fontsize=title_size,
            fontweight="bold",
            color=SLATE_TEXT,
            zorder=4,
        )


def _zone(
    ax: plt.Axes,
    x: float,
    y: float,
    w: float,
    h: float,
    label: str,
    facecolor: str = SLATE_BG,
    edgecolor: str = SLATE_BORDER,
) -> None:
    rect = patches.FancyBboxPatch(
        (x, y),
        w,
        h,
        boxstyle="round,pad=0.008,rounding_size=0.016",
        facecolor=facecolor,
        edgecolor=edgecolor,
        linewidth=1.3,
        linestyle="--",
        zorder=1,
    )
    ax.add_patch(rect)
    ax.text(
        x + 0.014,
        y + h - 0.016,
        label,
        ha="left",
        va="top",
        fontsize=8.6,
        fontweight="bold",
        color=AZURE_DARK,
        zorder=2,
    )


def _arrow(
    ax: plt.Axes,
    x1: float,
    y1: float,
    x2: float,
    y2: float,
    label: str = "",
    color: str = AZURE_DARK,
    style: str = "-",
    lx_offset: float = 0.0,
    ly_offset: float = 0.015,
    rad: float = 0.0,
) -> None:
    ax.annotate(
        "",
        xy=(x2, y2),
        xytext=(x1, y1),
        zorder=5,
        arrowprops={
            "arrowstyle": "-|>",
            "color": color,
            "lw": 1.5,
            "linestyle": style,
            "connectionstyle": f"arc3,rad={rad}",
        },
    )
    if label:
        mx = (x1 + x2) / 2 + lx_offset
        my = (y1 + y2) / 2 + ly_offset
        ax.text(
            mx,
            my,
            label,
            ha="center",
            va="center",
            fontsize=7.3,
            fontweight="bold",
            color=color,
            zorder=6,
            bbox={
                "boxstyle": "round,pad=0.16",
                "facecolor": "#FFFFFF",
                "edgecolor": color,
                "linewidth": 0.5,
                "alpha": 0.95,
            },
        )


def generate_architecture_diagram() -> Path:
    """Render clean non-overlapping Azure serverless security architecture diagram."""
    fig, ax = plt.subplots(figsize=(14.5, 9.0), dpi=220)
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")
    fig.patch.set_facecolor("#FFFFFF")

    # Header banner
    header = patches.Rectangle((0, 0.925), 1, 0.075, facecolor=AZURE_DARK, edgecolor="none", zorder=2)
    ax.add_patch(header)
    ax.text(
        0.5,
        0.963,
        "Architektura bezpiecznego systemu serverless w Microsoft Azure (Temat 6)",
        ha="center",
        va="center",
        fontsize=13.5,
        fontweight="bold",
        color="#FFFFFF",
        zorder=3,
    )

    # Top row zones (y: 0.35 -> 0.90) with generous internal padding below titles
    _zone(ax, 0.018, 0.50, 0.195, 0.40, "Strefa zewnętrzna (TLS 1.2+)", facecolor="#F8FAFC")
    _zone(
        ax,
        0.245,
        0.35,
        0.385,
        0.55,
        "Azure Function App (Linux Y1, Python 3.11, HTTPS-only)",
        facecolor=AZURE_LIGHT,
        edgecolor=AZURE_BLUE,
    )
    _zone(
        ax,
        0.725,
        0.35,
        0.257,
        0.55,
        "Azure Storage Account (RBAC-only)",
        facecolor=GREEN_BG,
        edgecolor=GREEN_BORDER,
    )

    # Bottom row zones (y: 0.05 -> 0.285)
    _zone(
        ax,
        0.018,
        0.05,
        0.455,
        0.235,
        "Tożsamość i Zarządzanie Sekretami",
        facecolor=PURPLE_BG,
        edgecolor=PURPLE_BORDER,
    )
    _zone(
        ax,
        0.505,
        0.05,
        0.477,
        0.235,
        "Centralne Logowanie i Monitoring Bezpieczeństwa",
        facecolor=AMBER_BG,
        edgecolor=AMBER_BORDER,
    )

    # External clients
    _box(
        ax,
        0.032,
        0.735,
        0.167,
        0.115,
        "Klient API",
        "HTTPS + Function Key\n+ Entra ID / X-Api-Key",
        edgecolor=AZURE_BLUE,
    )
    _box(
        ax,
        0.032,
        0.535,
        0.167,
        0.115,
        "Atakujący / Klient",
        "Brak tokenu lub\nbezpośredni GET Blob",
        facecolor=RED_BG,
        edgecolor=RED_BORDER,
    )

    # Azure Functions (stacked cleanly inside Function App zone so NO arrows cross boxes!)
    _box(
        ax,
        0.262,
        0.745,
        0.351,
        0.105,
        "1. http_ingest_document (POST /api/documents)",
        "AuthLevel.FUNCTION + Entra ID/Key | Walidacja Pydantic + Podpis HMAC",
        edgecolor=AZURE_BLUE,
    )
    _box(
        ax,
        0.262,
        0.615,
        0.351,
        0.100,
        "2. blob_scan_document (Blob Trigger)",
        "Skaner magic bytes (MZ/ELF) + XSS/SQLi -> verified / quarantine",
        edgecolor=AZURE_BLUE,
    )
    _box(
        ax,
        0.262,
        0.485,
        0.351,
        0.100,
        "3. queue_audit_processor (Queue Trigger)",
        "Weryfikacja HMAC-SHA256 + schematu | Błędy (3x) -> poison queue",
        edgecolor=AZURE_BLUE,
    )
    _box(
        ax,
        0.262,
        0.372,
        0.351,
        0.085,
        "4. http_health (GET /api/health)",
        "Diagnostyka łączności Managed Identity z Key Vault (bez sekretów)",
        edgecolor=AZURE_BLUE,
    )

    # Storage containers & queues (aligned horizontally with the functions that use them!)
    _box(
        ax,
        0.742,
        0.755,
        0.224,
        0.095,
        "Blob: incoming-documents",
        "PublicAccess: None | TLS 1.2",
        edgecolor=GREEN_BORDER,
    )
    _box(
        ax,
        0.742,
        0.625,
        0.224,
        0.095,
        "Blob: verified / quarantine",
        "Separacja plików podejrzanych",
        edgecolor=GREEN_BORDER,
    )
    _box(
        ax,
        0.742,
        0.495,
        0.224,
        0.095,
        "Queue: document-processing",
        "Komunikaty podpisane HMAC",
        edgecolor=GREEN_BORDER,
    )
    _box(
        ax,
        0.742,
        0.372,
        0.224,
        0.092,
        "Blob: audit-logs + Poison Q",
        "Audyt JSON + błędne komunikaty",
        edgecolor=GREEN_BORDER,
    )

    # Identity & Key Vault
    _box(
        ax,
        0.034,
        0.075,
        0.202,
        0.155,
        "Microsoft Entra ID",
        "Easy Auth v2 + Rola\nDocument.Ingest\n+ Managed Identity",
        edgecolor=PURPLE_BORDER,
    )
    _box(
        ax,
        0.256,
        0.075,
        0.200,
        0.155,
        "Azure Key Vault",
        "RBAC: Key Vault Secrets User\n• document-signing-key\n• api-client-key",
        edgecolor=PURPLE_BORDER,
    )

    # Monitoring
    _box(
        ax,
        0.522,
        0.075,
        0.212,
        0.155,
        "Application Insights",
        "OpenTelemetry + Logi JSON\ncorrelation_id, maskowanie\nsekretów ([REDACTED])",
        edgecolor=AMBER_BORDER,
    )
    _box(
        ax,
        0.754,
        0.075,
        0.212,
        0.155,
        "Log Analytics Workspace",
        "Zapytania KQL (401/403,\nkwarantanna) + Key Vault\nAuditEvent",
        edgecolor=AMBER_BORDER,
    )

    # Clean non-crossing arrows in the dedicated corridor between columns!
    _arrow(ax, 0.201, 0.795, 0.260, 0.795, "HTTPS", AZURE_DARK, ly_offset=0.024)
    _arrow(ax, 0.201, 0.610, 0.260, 0.765, "401/403", RED_BORDER, style="--", lx_offset=-0.012, ly_offset=0.018)

    # Corridor x: 0.615 -> 0.740 (plenty of room for crisp labels!)
    _arrow(ax, 0.615, 0.805, 0.740, 0.805, "Upload (RBAC)", GREEN_BORDER, ly_offset=0.022)
    _arrow(ax, 0.615, 0.765, 0.740, 0.560, "Enqueue HMAC", AZURE_DARK, lx_offset=0.002, ly_offset=0.025, rad=-0.08)
    _arrow(ax, 0.740, 0.765, 0.615, 0.680, "Blob Trigger", GREEN_BORDER, lx_offset=-0.004, ly_offset=0.020)
    _arrow(ax, 0.615, 0.650, 0.740, 0.672, "Verified / Quar.", AMBER_BORDER, ly_offset=-0.020)
    _arrow(ax, 0.740, 0.525, 0.615, 0.535, "Queue Trigger", AZURE_DARK, ly_offset=0.022)
    _arrow(ax, 0.615, 0.500, 0.740, 0.422, "Audyt / Poison", GREEN_BORDER, lx_offset=0.002, ly_offset=-0.020)

    # Vertical connections from Function App bottom edge (y=0.35) to bottom zones (y=0.285)
    _arrow(ax, 0.135, 0.285, 0.275, 0.350, "RBAC / Principal", PURPLE_BORDER, lx_offset=-0.018, ly_offset=0.005)
    _arrow(ax, 0.355, 0.350, 0.355, 0.285, "GetSecret (MI)", PURPLE_BORDER, lx_offset=0.062, ly_offset=0.0)
    _arrow(ax, 0.575, 0.350, 0.625, 0.285, "Telemetria JSON", AMBER_BORDER, lx_offset=0.068, ly_offset=0.0)
    _arrow(ax, 0.735, 0.152, 0.752, 0.152, "", AMBER_BORDER)
    _arrow(
        ax,
        0.456,
        0.095,
        0.754,
        0.065,
        "Key Vault AuditEvent",
        PURPLE_BORDER,
        style=":",
        lx_offset=0.0,
        ly_offset=-0.012,
        rad=0.08,
    )

    # Footer note
    ax.text(
        0.5,
        0.016,
        "Zasada najmniejszych uprawnień: brak sekretów w kodzie, allowBlobPublicAccess=false, allowSharedKeyAccess=false, TLS 1.2+, RBAC Data Plane.",
        ha="center",
        va="center",
        fontsize=8.0,
        style="italic",
        color=MUTED_TEXT,
    )

    out_path = DOCS_DIR / "diagram_architektury.png"
    fig.savefig(out_path, bbox_inches="tight", dpi=220)
    plt.close(fig)
    return out_path


def generate_data_flow_diagram() -> Path:
    """Render clean data-flow diagram with positive path and security negative paths."""
    fig, ax = plt.subplots(figsize=(14.5, 7.3), dpi=220)
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")
    fig.patch.set_facecolor("#FFFFFF")

    header = patches.Rectangle((0, 0.91), 1, 0.09, facecolor=AZURE_DARK, edgecolor="none", zorder=2)
    ax.add_patch(header)
    ax.text(
        0.5,
        0.955,
        "Przepływ danych i granice zaufania (Ścieżka pozytywna vs Scenariusze negatywne)",
        ha="center",
        va="center",
        fontsize=13.5,
        fontweight="bold",
        color="#FFFFFF",
        zorder=3,
    )

    # Happy path row
    _zone(
        ax,
        0.02,
        0.50,
        0.96,
        0.38,
        "1. Ścieżka pozytywna (autoryzowany dokument, czysty skan, poprawny podpis HMAC)",
        facecolor=GREEN_BG,
        edgecolor=GREEN_BORDER,
    )
    steps_ok = [
        (0.04, "1. Żądanie HTTP", "POST /api/documents\nEntra ID + Rola\nDocument.Ingest"),
        (0.23, "2. Walidacja", "Pydantic v2:\nnazwa, rozszerzenie,\nrozmiar <= 1 MiB"),
        (0.42, "3. Podpis + Zapis", "Key Vault (MI) -> HMAC\nBlob: incoming\nQueue: processing"),
        (0.61, "4. Blob Trigger", "Skan magic bytes\n+ wzorce XSS/SQLi\n-> verified-documents"),
        (0.80, "5. Queue Trigger", "Weryfikacja HMAC\n-> audit-logs/*.json\n+ App Insights INFO"),
    ]
    for idx, (x, title, sub) in enumerate(steps_ok):
        _box(ax, x, 0.565, 0.16, 0.225, title, sub, edgecolor=GREEN_BORDER, title_size=9.2, sub_size=7.8)
        if idx < len(steps_ok) - 1:
            _arrow(ax, x + 0.162, 0.678, steps_ok[idx + 1][0] - 0.002, 0.678, "", GREEN_BORDER)

    # Negative / security controls row
    _zone(
        ax,
        0.02,
        0.07,
        0.96,
        0.39,
        "2. Ścieżki negatywne i reakcje mechanizmów bezpieczeństwa (Testy T02–T09)",
        facecolor=RED_BG,
        edgecolor=RED_BORDER,
    )
    steps_neg = [
        (0.04, "T02 / T03: Brak/Zły token", "Odrzucenie 401/403\nBrak zapisu w Storage\nLog: auth.failed"),
        (0.23, "T04: Anonimowy Blob", "allowBlobPublicAccess\n= false -> HTTP 403/404\nBrak roli -> 503 + log"),
        (0.42, "T05: Złe dane / ../", "Path traversal / .exe\nOdrzucenie HTTP 400\nLog: validation_failed"),
        (0.61, "T06: Plik MZ / <script>", "Blob Trigger wykrywa\nzagrożenie -> przenosi\ndo quarantine-documents"),
        (0.80, "T07: Zły HMAC / JSON", "Queue Trigger zgłasza\nbłąd -> po 3 próbach\n-> poison queue + ERROR"),
    ]
    for x, title, sub in steps_neg:
        _box(ax, x, 0.135, 0.16, 0.235, title, sub, facecolor="#FFFFFF", edgecolor=RED_BORDER, title_size=8.6, sub_size=7.6)

    ax.text(
        0.5,
        0.025,
        "Każde zdarzenie posiada unikalny X-Correlation-Id przekazywany do Application Insights z automatycznym maskowaniem sekretów ([REDACTED]).",
        ha="center",
        va="center",
        fontsize=8.2,
        style="italic",
        color=MUTED_TEXT,
    )

    out_path = DOCS_DIR / "diagram_przeplywu_danych.png"
    fig.savefig(out_path, bbox_inches="tight", dpi=220)
    plt.close(fig)
    return out_path


if __name__ == "__main__":
    p1 = generate_architecture_diagram()
    p2 = generate_data_flow_diagram()
    print(f"Generated: {p1}")
    print(f"Generated: {p2}")
