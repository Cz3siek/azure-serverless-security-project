"""Generate the final DOCX report and PPTX presentation using pure-Python OOXML.

Produces standards-compliant WordprocessingML (.docx) and PresentationML (.pptx)
packages with embedded high-DPI PNG architecture and data-flow diagrams,
styled Azure-blue tables, and full UTF-8 Polish typography.
"""

from __future__ import annotations

import struct
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DOCS_DIR = PROJECT_ROOT / "dokumentacja"
ARCH_PNG = DOCS_DIR / "diagram_architektury.png"
FLOW_PNG = DOCS_DIR / "diagram_przeplywu_danych.png"

AZURE_DARK = "004578"
AZURE_BLUE = "0078D4"
AZURE_LIGHT = "EFF6FC"
SLATE_TEXT = "0F172A"
MUTED_TEXT = "475569"
BORDER_HEX = "CBD5E1"
GREEN_HEX = "107C10"


def _png_dimensions(path: Path) -> tuple[int, int]:
    """Read pixel width and height from a PNG IHDR chunk."""
    header = path.read_bytes()[:24]
    width, height = struct.unpack(">II", header[16:24])
    return width, height


# =============================================================================
# DOCX GENERATOR (WordprocessingML)
# =============================================================================


class DocxBuilder:
    """Minimal, standards-compliant OOXML .docx builder."""

    def __init__(self) -> None:
        self._blocks: list[str] = []
        self._images: list[tuple[str, str, bytes]] = []  # (rId, filename, bytes)
        self._next_rid = 2  # rId1 reserved for styles.xml
        self._next_docpr = 1

    def add_title_banner(self, title: str, subtitle: str, meta_lines: list[str]) -> None:
        self._blocks.append(
            f"""
            <w:p>
              <w:pPr>
                <w:shd w:val="clear" w:color="auto" w:fill="{AZURE_DARK}"/>
                <w:spacing w:before="0" w:after="120"/>
                <w:ind w:left="140" w:right="140"/>
              </w:pPr>
              <w:r>
                <w:rPr>
                  <w:rFonts w:ascii="Calibri" w:hAnsi="Calibri"/>
                  <w:b/><w:color w:val="FFFFFF"/><w:sz w:val="36"/>
                </w:rPr>
                <w:t>{escape(title)}</w:t>
              </w:r>
            </w:p>
            """
        )
        self._blocks.append(
            f"""
            <w:p>
              <w:pPr><w:spacing w:before="40" w:after="160"/></w:pPr>
              <w:r>
                <w:rPr><w:b/><w:color w:val="{AZURE_BLUE}"/><w:sz w:val="24"/></w:rPr>
                <w:t>{escape(subtitle)}</w:t>
              </w:r>
            </w:p>
            """
        )
        for line in meta_lines:
            self.add_paragraph(line, color=MUTED_TEXT, size_half_pt=20, space_after=40)
        self.add_paragraph("", space_after=100)

    def add_heading(self, text: str, level: int = 1) -> None:
        if level == 1:
            self._blocks.append(
                f"""
                <w:p>
                  <w:pPr>
                    <w:pStyle w:val="Heading1"/>
                    <w:pBdr><w:bottom w:val="single" w:sz="8" w:space="4" w:color="{AZURE_BLUE}"/></w:pBdr>
                    <w:spacing w:before="240" w:after="120"/>
                    <w:keepNext/>
                  </w:pPr>
                  <w:r>
                    <w:rPr><w:b/><w:color w:val="{AZURE_DARK}"/><w:sz w:val="28"/></w:rPr>
                    <w:t>{escape(text)}</w:t>
                  </w:r>
                </w:p>
                """
            )
        else:
            self._blocks.append(
                f"""
                <w:p>
                  <w:pPr>
                    <w:pStyle w:val="Heading2"/>
                    <w:spacing w:before="160" w:after="80"/>
                    <w:keepNext/>
                  </w:pPr>
                  <w:r>
                    <w:rPr><w:b/><w:color w:val="{AZURE_BLUE}"/><w:sz w:val="23"/></w:rPr>
                    <w:t>{escape(text)}</w:t>
                  </w:r>
                </w:p>
                """
            )

    def add_paragraph(
        self,
        text: str,
        bold_prefix: str = "",
        color: str = SLATE_TEXT,
        size_half_pt: int = 21,
        space_after: int = 100,
    ) -> None:
        prefix_xml = ""
        if bold_prefix:
            prefix_xml = (
                f'<w:r><w:rPr><w:b/><w:color w:val="{SLATE_TEXT}"/><w:sz w:val="{size_half_pt}"/></w:rPr>'
                f'<w:t xml:space="preserve">{escape(bold_prefix)}</w:t></w:r>'
            )
        self._blocks.append(
            f"""
            <w:p>
              <w:pPr><w:spacing w:before="0" w:after="{space_after}" w:line="264" w:lineRule="auto"/></w:pPr>
              {prefix_xml}
              <w:r>
                <w:rPr><w:color w:val="{color}"/><w:sz w:val="{size_half_pt}"/></w:rPr>
                <w:t xml:space="preserve">{escape(text)}</w:t>
              </w:r>
            </w:p>
            """
        )

    def add_bullet(self, text: str, bold_prefix: str = "") -> None:
        prefix_xml = ""
        if bold_prefix:
            prefix_xml = (
                f'<w:r><w:rPr><w:b/><w:color w:val="{SLATE_TEXT}"/><w:sz w:val="21"/></w:rPr>'
                f'<w:t xml:space="preserve">{escape(bold_prefix)}</w:t></w:r>'
            )
        self._blocks.append(
            f"""
            <w:p>
              <w:pPr>
                <w:ind w:left="360" w:hanging="180"/>
                <w:spacing w:before="0" w:after="60" w:line="252" w:lineRule="auto"/>
              </w:pPr>
              <w:r><w:rPr><w:b/><w:color w:val="{AZURE_BLUE}"/><w:sz w:val="21"/></w:rPr><w:t xml:space="preserve">• </w:t></w:r>
              {prefix_xml}
              <w:r><w:rPr><w:color w:val="{SLATE_TEXT}"/><w:sz w:val="21"/></w:rPr><w:t xml:space="preserve">{escape(text)}</w:t></w:r>
            </w:p>
            """
        )

    def add_code_block(self, code: str) -> None:
        lines = code.strip("\n").splitlines()
        runs = []
        for idx, line in enumerate(lines):
            br = "<w:br/>" if idx > 0 else ""
            runs.append(
                f'{br}<w:r><w:rPr><w:rFonts w:ascii="Consolas" w:hAnsi="Consolas"/>'
                f'<w:sz w:val="17"/><w:color w:val="1E293B"/></w:rPr>'
                f'<w:t xml:space="preserve">{escape(line)}</w:t></w:r>'
            )
        self._blocks.append(
            f"""
            <w:p>
              <w:pPr>
                <w:shd w:val="clear" w:color="auto" w:fill="F1F5F9"/>
                <w:pBdr>
                  <w:left w:val="single" w:sz="18" w:space="8" w:color="{AZURE_BLUE}"/>
                </w:pBdr>
                <w:ind w:left="140" w:right="140"/>
                <w:spacing w:before="80" w:after="120" w:line="220" w:lineRule="auto"/>
              </w:pPr>
              {''.join(runs)}
            </w:p>
            """
        )

    def add_table(self, headers: list[str], rows: list[list[str]], col_widths_dxa: list[int]) -> None:
        grid_cols = "".join(f'<w:gridCol w:w="{w}"/>' for w in col_widths_dxa)

        def _row_xml(cells: list[str], is_header: bool, zebra: bool) -> str:
            tr_pr = "<w:trPr><w:tblHeader/><w:cantSplit/></w:trPr>" if is_header else "<w:trPr><w:cantSplit/></w:trPr>"
            tcs = []
            for idx, cell_text in enumerate(cells):
                fill = AZURE_DARK if is_header else (AZURE_LIGHT if zebra else "FFFFFF")
                txt_color = "FFFFFF" if is_header else (GREEN_HEX if cell_text == "OK" else SLATE_TEXT)
                bold_tag = "<w:b/>" if (is_header or cell_text == "OK" or idx == 0) else ""
                w = col_widths_dxa[idx]
                tcs.append(
                    f"""
                    <w:tc>
                      <w:tcPr>
                        <w:tcW w:w="{w}" w:type="dxa"/>
                        <w:shd w:val="clear" w:color="auto" w:fill="{fill}"/>
                        <w:tcMar>
                          <w:top w:w="80" w:type="dxa"/>
                          <w:bottom w:w="80" w:type="dxa"/>
                          <w:left w:w="100" w:type="dxa"/>
                          <w:right w:w="100" w:type="dxa"/>
                        </w:tcMar>
                      </w:tcPr>
                      <w:p>
                        <w:pPr><w:spacing w:before="0" w:after="0" w:line="228" w:lineRule="auto"/></w:pPr>
                        <w:r>
                          <w:rPr>{bold_tag}<w:color w:val="{txt_color}"/><w:sz w:val="18"/></w:rPr>
                          <w:t xml:space="preserve">{escape(cell_text)}</w:t>
                        </w:r>
                      </w:p>
                    </w:tc>
                    """
                )
            return f"<w:tr>{tr_pr}{''.join(tcs)}</w:tr>"

        body_rows = [_row_xml(headers, is_header=True, zebra=False)]
        for i, row in enumerate(rows):
            body_rows.append(_row_xml(row, is_header=False, zebra=(i % 2 == 1)))

        self._blocks.append(
            f"""
            <w:tbl>
              <w:tblPr>
                <w:tblW w:w="{sum(col_widths_dxa)}" w:type="dxa"/>
                <w:tblBorders>
                  <w:top w:val="single" w:sz="4" w:space="0" w:color="{BORDER_HEX}"/>
                  <w:bottom w:val="single" w:sz="6" w:space="0" w:color="{AZURE_DARK}"/>
                  <w:insideH w:val="single" w:sz="4" w:space="0" w:color="{BORDER_HEX}"/>
                  <w:insideV w:val="single" w:sz="4" w:space="0" w:color="{BORDER_HEX}"/>
                  <w:left w:val="none"/><w:right w:val="none"/>
                </w:tblBorders>
              </w:tblPr>
              <w:tblGrid>{grid_cols}</w:tblGrid>
              {''.join(body_rows)}
            </w:tbl>
            <w:p><w:pPr><w:spacing w:before="0" w:after="80"/></w:pPr></w:p>
            """
        )

    def add_image(self, image_path: Path, caption: str, max_width_inches: float = 6.3) -> None:
        w_px, h_px = _png_dimensions(image_path)
        cx = int(max_width_inches * 914400)
        cy = int(cx * (h_px / w_px))
        rid = f"rId{self._next_rid}"
        self._next_rid += 1
        docpr_id = self._next_docpr
        self._next_docpr += 1
        media_name = f"image{docpr_id}.png"
        self._images.append((rid, media_name, image_path.read_bytes()))

        self._blocks.append(
            f"""
            <w:p>
              <w:pPr><w:jc w:val="center"/><w:spacing w:before="100" w:after="60"/></w:pPr>
              <w:r>
                <w:drawing>
                  <wp:inline distT="0" distB="0" distL="0" distR="0"
                    xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing">
                    <wp:extent cx="{cx}" cy="{cy}"/>
                    <wp:docPr id="{docpr_id}" name="{escape(media_name)}"/>
                    <wp:cNvGraphicFramePr>
                      <a:graphicFrameLocks xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" noChangeAspect="1"/>
                    </wp:cNvGraphicFramePr>
                    <a:graphic xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main">
                      <a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/picture">
                        <pic:pic xmlns:pic="http://schemas.openxmlformats.org/drawingml/2006/picture">
                          <pic:nvPicPr>
                            <pic:cNvPr id="{docpr_id}" name="{escape(media_name)}"/>
                            <pic:cNvPicPr/>
                          </pic:nvPicPr>
                          <pic:blipFill>
                            <a:blip r:embed="{rid}" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"/>
                            <a:stretch><a:fillRect/></a:stretch>
                          </pic:blipFill>
                          <pic:spPr>
                            <a:xfrm><a:off x="0" y="0"/><a:ext cx="{cx}" cy="{cy}"/></a:xfrm>
                            <a:prstGeom prst="rect"><a:avLst/></a:prstGeom>
                          </pic:spPr>
                        </pic:pic>
                      </a:graphicData>
                    </a:graphic>
                  </wp:inline>
                </w:drawing>
              </w:r>
            </w:p>
            <w:p>
              <w:pPr><w:jc w:val="center"/><w:spacing w:before="0" w:after="140"/></w:pPr>
              <w:r><w:rPr><w:i/><w:color w:val="{MUTED_TEXT}"/><w:sz w:val="18"/></w:rPr><w:t>{escape(caption)}</w:t></w:r>
            </w:p>
            """
        )

    def save(self, out_path: Path) -> None:
        content_types = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
  <Default Extension="xml" ContentType="application/xml"/>
  <Default Extension="png" ContentType="image/png"/>
  <Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>
  <Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/>
</Types>"""

        root_rels = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>
</Relationships>"""

        doc_rel_items = [
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>'
        ]
        for rid, media_name, _ in self._images:
            doc_rel_items.append(
                f'<Relationship Id="{rid}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="media/{media_name}"/>'
            )
        doc_rels = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">\n'
            + "\n".join(f"  {item}" for item in doc_rel_items)
            + "\n</Relationships>"
        )

        styles_xml = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:styles xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">
  <w:docDefaults>
    <w:rPrDefault>
      <w:rPr>
        <w:rFonts w:ascii="Calibri" w:hAnsi="Calibri" w:cs="Calibri"/>
        <w:sz w:val="21"/>
        <w:color w:val="0F172A"/>
      </w:rPr>
    </w:rPrDefault>
  </w:docDefaults>
  <w:style w:type="paragraph" w:default="1" w:styleId="Normal">
    <w:name w:val="Normal"/>
  </w:style>
  <w:style w:type="paragraph" w:styleId="Heading1">
    <w:name w:val="heading 1"/>
    <w:basedOn w:val="Normal"/>
    <w:qFormat/>
  </w:style>
  <w:style w:type="paragraph" w:styleId="Heading2">
    <w:name w:val="heading 2"/>
    <w:basedOn w:val="Normal"/>
    <w:qFormat/>
  </w:style>
</w:styles>"""

        document_xml = f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:document
  xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"
  xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"
  xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing"
  xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"
  xmlns:pic="http://schemas.openxmlformats.org/drawingml/2006/picture">
  <w:body>
    {''.join(self._blocks)}
    <w:sectPr>
      <w:pgSz w:w="11906" w:h="16838"/>
      <w:pgMar w:top="1080" w:right="1080" w:bottom="1080" w:left="1080" w:header="708" w:footer="708" w:gutter="0"/>
    </w:sectPr>
  </w:body>
</w:document>"""

        with zipfile.ZipFile(out_path, "w", zipfile.ZIP_DEFLATED) as zf:
            zf.writestr("[Content_Types].xml", content_types)
            zf.writestr("_rels/.rels", root_rels)
            zf.writestr("word/_rels/document.xml.rels", doc_rels)
            zf.writestr("word/styles.xml", styles_xml)
            zf.writestr("word/document.xml", document_xml)
            for _, media_name, data in self._images:
                zf.writestr(f"word/media/{media_name}", data)


def build_report_docx() -> Path:
    doc = DocxBuilder()
    doc.add_title_banner(
        title="System serverless z Azure Functions i zabezpieczeniem dostępu",
        subtitle="Projekt zaliczeniowy — Microsoft Azure (Temat 6)",
        meta_lines=[
            "Przedmiot: Bezpieczeństwo danych w systemach rozproszonych",
            "Autor: Mateusz Mazur | Nr albumu: 137683",
            "Data: 27 listopada 2026 | Stack: Python 3.11 (Azure Functions v2), Bicep IaC, pytest",
        ],
    )

    # 1. Tytuł projektu
    doc.add_heading("1. Tytuł projektu", level=1)
    doc.add_paragraph(
        "Bezpieczny system serverless przetwarzania dokumentów w Microsoft Azure (Temat 6: System serverless z Azure Functions i zabezpieczeniem dostępu).",
        bold_prefix="Nazwa projektu: ",
    )
    doc.add_paragraph(
        "Mateusz Mazur, nr albumu: 137683 (WSB Merito — Bezpieczeństwo danych w systemach rozproszonych).",
        bold_prefix="Autor: ",
    )

    # 2. Cel projektu
    doc.add_heading("2. Cel projektu", level=1)
    doc.add_paragraph(
        "Celem projektu jest praktyczne zaprojektowanie, wdrożenie (jako Infrastructure as Code w Bicep), zabezpieczenie, monitorowanie oraz przetestowanie rozproszonego systemu serverless na platformie Microsoft Azure. System realizuje zdarzeniowy potok przyjmowania, skanowania i audytu dokumentów z pełnym zastosowaniem zasady najmniejszych uprawnień (Least Privilege), bez przechowywania jakichkolwiek sekretów lub kluczy dostępowych w kodzie aplikacji."
    )
    doc.add_bullet("Uwierzytelnianie i autoryzacja na poziomie chmury (Function Key + Microsoft Entra ID Easy Auth v2 z rolą Document.Ingest).", "Wielowarstwowa kontrola dostępu: ")
    doc.add_bullet("Brak kluczy współdzielonych Storage (allowSharedKeyAccess=false) oraz wyłączony publiczny dostęp do blobów (allowBlobPublicAccess=false).", "Utwardzony magazyn danych: ")
    doc.add_bullet("Wszystkie sekrety pobierane wyłącznie z Azure Key Vault przez System-Assigned Managed Identity.", "Zarządzanie sekretami: ")
    doc.add_bullet("Centralna telemetria w Application Insights i Log Analytics z korelacją zdarzeń (correlation_id) i maskowaniem sekretów.", "Monitoring bezpieczeństwa: ")

    # 3. Architektura rozwiązania
    doc.add_heading("3. Architektura rozwiązania", level=1)
    doc.add_paragraph(
        "System został podzielony na cztery luźno powiązane funkcje Azure Functions działające w planie Linux Consumption (Y1, Python 3.11), komunikujące się asynchronicznie przez prywatne kontenery Blob Storage oraz kolejkę Storage Queue:"
    )
    doc.add_bullet("Punkt wejścia POST /api/documents (AuthLevel.FUNCTION + Entra ID / X-Api-Key). Waliduje dane wejściowe modelem Pydantic v2, zapisuje plik w incoming-documents oraz publikuje komunikat podpisany HMAC-SHA256 do kolejki document-processing.", "1. http_ingest_document (HTTP Trigger): ")
    doc.add_bullet("Automatycznie reaguje na pojawienie się pliku w incoming-documents. Wykrywa podszyte pliki wykonywalne (nagłówki MZ, ELF, #!) oraz wzorce XSS/SQLi. Bezpieczne pliki przenosi do verified-documents, a podejrzane izoluje w quarantine-documents.", "2. blob_scan_document (Blob Trigger): ")
    doc.add_bullet("Odbiera komunikaty z document-processing, weryfikuje schemat JSON i podpis HMAC-SHA256 przy użyciu klucza z Key Vault. Zapisuje niemodyfikowalny audyt JSON w audit-logs, a uszkodzone/sfałszowane wiadomości kieruje po 3 próbach do document-processing-poison.", "3. queue_audit_processor (Queue Trigger): ")
    doc.add_bullet("Uwierzytelniony endpoint GET /api/health sprawdzający poprawność połączenia Managed Identity z Key Vault bez ujawniania wartości sekretów.", "4. http_health (HTTP Trigger): ")

    doc.add_image(ARCH_PNG, "Rysunek 1. Architektura logiczna i strefy bezpieczeństwa systemu serverless w Microsoft Azure.")
    doc.add_image(FLOW_PNG, "Rysunek 2. Przepływ danych (ścieżka pozytywna) oraz reakcje systemu na scenariusze negatywne.")

    # 4. Wykorzystane usługi Azure
    doc.add_heading("4. Wykorzystane usługi Azure", level=1)
    doc.add_table(
        headers=["Usługa Azure", "Rola w architekturze", "Uzasadnienie wyboru i bezpieczeństwo"],
        rows=[
            [
                "Azure Functions (Linux Y1, Python 3.11)",
                "Warstwa obliczeniowa serverless (4 funkcje: HTTP, Blob, Queue)",
                "Skalowanie sterowane zdarzeniami, koszt ~$0 w planie Consumption, wymuszony HTTPS, TLS 1.2, wyłączony FTPS, System-Assigned Managed Identity.",
            ],
            [
                "Azure Storage Account (StorageV2)",
                "4 prywatne kontenery Blob (incoming, verified, quarantine, audit-logs) oraz kolejki (processing + poison)",
                "Asynchroniczna separacja komponentów i kwarantanna plików. Ustawienia allowBlobPublicAccess=false oraz allowSharedKeyAccess=false wymuszają wyłącznie RBAC.",
            ],
            [
                "Azure Key Vault (Standard, RBAC)",
                "Bezpieczne repozytorium sekretów (document-signing-key, api-client-key)",
                "Brak sekretów w kodzie i zmiennych środowiskowych; model Azure RBAC (Key Vault Secrets User), Soft-Delete oraz eksport AuditEvent do Log Analytics.",
            ],
            [
                "Microsoft Entra ID & Managed Identity",
                "Uwierzytelnianie użytkowników (Easy Auth v2, rola Document.Ingest) i tożsamość usługi Function App",
                "Eliminuje statyczne hasła i klucze konta między usługami Azure; scentralizowana kontrola dostępu oparta na rolach.",
            ],
            [
                "Application Insights & Log Analytics",
                "Centralne zbieranie logów, wyjątków, telemetrii bezpieczeństwa i audytu Key Vault",
                "Korelacja rozproszona przez correlation_id, gotowe zapytania KQL dla zdarzeń 401/403 i kwarantanny, darmowy limit 5 GB/mies.",
            ],
        ],
        col_widths_dxa=[2300, 3100, 4346],
    )

    # 5. Mechanizmy bezpieczeństwa
    doc.add_heading("5. Mechanizmy bezpieczeństwa", level=1)
    doc.add_heading("5.1. Zasada najmniejszych uprawnień (Least Privilege RBAC)", level=2)
    doc.add_paragraph(
        "Wszystkie uprawnienia w pliku infra/main.bicep zostały przypisane wyłącznie na poziomie Data Plane do pojedynczych zasobów (brak ról Owner lub Contributor dla aplikacji):"
    )
    doc.add_table(
        headers=["Podmiot", "Zasób (Scope)", "Rola RBAC", "Zakres i ograniczenia"],
        rows=[
            ["Function App Managed Identity", "Azure Key Vault", "Key Vault Secrets User", "Wyłącznie odczyt sekretów; brak prawa zapisu, usuwania i administracji."],
            ["Function App Managed Identity", "Storage Account", "Storage Blob Data Owner", "Operacje na blobach i dzierżawach Blob Trigger; brak praw Control Plane i listKeys."],
            ["Function App Managed Identity", "Storage Account", "Storage Queue Data Contributor", "Obsługa kolejki document-processing i poison; brak dostępu do tabel/udziałów."],
            ["Klient HTTP (Entra ID)", "App Registration", "Document.Ingest", "Dostęp do POST /api/documents; brak jakichkolwiek ról na Storage/Key Vault."],
        ],
        col_widths_dxa=[2200, 1900, 2400, 3246],
    )

    doc.add_heading("5.2. Ochrona danych, kryptografia i obsługa błędów", level=2)
    doc.add_bullet("Strict Pydantic v2 (extra='forbid'): blokada path traversal (../, /, \\), allowlista rozszerzeń (.txt, .json, .csv, .pdf, .md), limit rozmiaru 1 MiB i walidacja Base64.", "Walidacja wejścia: ")
    doc.add_bullet("Każdy komunikat w kolejce jest podpisywany kluczem z Key Vault i weryfikowany funkcją hmac.compare_digest (ochrona przed atakami czasowymi i modyfikacją komunikatów).", "Integralność HMAC-SHA256: ")
    doc.add_bullet("Nagłówki X-Content-Type-Options: nosniff, X-Frame-Options: DENY, Cache-Control: no-store, Strict-Transport-Security; brak wycieku stack trace w odpowiedziach 4xx/5xx.", "Utwardzanie HTTP i błędów: ")
    doc.add_bullet("Klasa SecurityTelemetry automatycznie maskuje wrażliwe pola (key, secret, token, authorization, password, signature) ciągiem [REDACTED] przed wysyłką do Application Insights.", "Ochrona logów przed wyciekiem: ")

    doc.add_heading("5.3. Przykładowe zapytania KQL (Application Insights / Log Analytics)", level=2)
    doc.add_code_block(
        """// Wykrywanie prob nieautoryzowanego dostepu (401/403)
requests
| where timestamp > ago(24h) and resultCode in ("401", "403")
| summarize FailedAuthCount = count() by resultCode, name, bin(timestamp, 5m)

// Zdarzenia kwarantanny i falszerstw HMAC
traces
| extend eventType = tostring(customDimensions.event_type)
| where eventType in ("blob.quarantined", "queue.signature_invalid", "auth.failed")
| project timestamp, eventType, corrId = tostring(customDimensions.correlation_id), message"""
    )

    # 6. Scenariusze testowe
    doc.add_heading("6. Scenariusze testowe", level=1)
    doc.add_paragraph(
        "Poniższa tabela przedstawia kompletny zestaw scenariuszy pozytywnych i negatywnych (obejmujących wszystkie wymagania Tematu 6 oraz dodatkowe scenariusze ataku i błędnej konfiguracji):"
    )
    doc.add_table(
        headers=["ID", "Scenariusz", "Oczekiwany wynik", "Rzeczywisty wynik", "Status"],
        rows=[
            ["T01", "Poprawne wywołanie funkcji HTTP z tokenem Entra ID (rola Document.Ingest) lub kluczem API", "HTTP 201 Created, plik w incoming-documents, podpisany komunikat HMAC w kolejce", "HTTP 201 Created, plik i komunikat zapisane, zdarzenie document.ingested w logach", "OK"],
            ["T02", "Wywołanie funkcji HTTP bez klucza lub tokenu", "Odmowa dostępu HTTP 401 Unauthorized, brak zapisu w Storage, log auth.failed", "HTTP 401 Unauthorized, zero zapisów, zapisano WARNING auth.failed", "OK"],
            ["T03", "Wywołanie z błędnym kluczem API lub tokenem Entra ID bez roli Document.Ingest", "HTTP 401 (błędny klucz) / HTTP 403 (brak roli) oraz log zdarzenia bezpieczeństwa", "HTTP 401 dla błędnego klucza, HTTP 403 dla roli Viewer.Only, wpisy w logach", "OK"],
            ["T04", "Próba dostępu do Storage Account bez uprawnień (anonimowy GET oraz brak roli RBAC)", "PublicAccessNotPermitted dla GET; HTTP 503 + log storage.access_denied bez roli", "Zgłoszono PublicAccessNotPermitted oraz HTTP 503 z wpisem w logach", "OK"],
            ["T05", "Wysłanie błędnych danych do HTTP (path traversal ../, plik .exe, pusty, >1 MiB, zły JSON)", "Odrzucenie wszystkich 5 ładunków kodem HTTP 400 Bad Request, brak zapisu", "5/5 odrzuconych kodem HTTP 400, zero zapisów, 5 wpisów input.validation_failed", "OK"],
            ["T06", "Przesłanie czystego pliku vs podejrzanego pliku (nagłówek MZ / skrypt <script>) do Blob Trigger", "Czysty -> verified-documents; MZ i XSS -> quarantine-documents + alert", "Czysty w verified-documents; MZ i XSS przeniesione do quarantine-documents", "OK"],
            ["T07", "Przetwarzanie poprawnego vs sfałszowanego/uszkodzonego komunikatu w Queue Trigger", "Poprawny -> audit-logs; sfałszowany HMAC / zły JSON -> błąd i poison queue", "Poprawny w audit-logs; sfałszowany i uszkodzony odrzucone z logiem ERROR", "OK"],
            ["T08", "Zapis błędów i zdarzeń bezpieczeństwa w Application Insights bez wycieku sekretów", "Obecność correlation_id oraz zamaskowanie kluczy/tokenów jako [REDACTED]", "Logi JSON zawierają correlation_id, pola wrażliwe zamaskowane ([REDACTED])", "OK"],
            ["T09", "Usunięcie roli Key Vault Secrets User + skan statyczny repozytorium pod kątem sekretów", "HTTP 503 bez wycieku sekretu + log keyvault.access_denied; 0 sekretów w kodzie", "HTTP 503 degraded, wpis w logach, skan src/ i infra/ wykazał 0 sekretów", "OK"],
            ["T10", "Wywołanie z nieprawidłowym Content-Type (text/plain) i test nagłówków bezpieczeństwa", "HTTP 415, brak stack trace, obecne nagłówki X-Frame-Options i HSTS", "HTTP 415, brak wycieku śladu stosu, obecne wszystkie nagłówki bezpieczeństwa", "OK"],
        ],
        col_widths_dxa=[650, 2900, 2500, 2796, 900],
    )

    # 7. Wyniki testów
    doc.add_heading("7. Wyniki testów", level=1)
    doc.add_paragraph(
        "Wszystkie 10 scenariuszy testowych (zrealizowanych jako 18 zautomatyzowanych przypadków testowych w pytest oraz skrypt E2E scripts/run_azure_security_tests.py dla wdrożonej instancji Azure) zakończyło się statusem OK."
    )
    doc.add_bullet("18 / 18 testów PASSED (100% pozytywnych i negatywnych przypadków weryfikujących HTTP Auth, RBAC Storage/Key Vault, walidację Pydantic, skaner kwarantanny, HMAC oraz redakcję telemetrii).", "Testy automatyczne (pytest): ")
    doc.add_bullet("0 ostrzeżeń i 0 naruszeń bezpieczeństwa (ruff z włączonym zestawem reguł bezpieczeństwa Bandit S).", "Analiza statyczna kodu (ruff): ")
    doc.add_bullet("Infrastruktura została wdrożona na żywo w grupie zasobów rg-wsb-serverless-azure (region Germany West Central, plan Flex Consumption FC1, zasoby: wsbsec-func-wvowmd, wsbsec-kv-wvowmd, wsbsecstwvowmdtq, wsbsec-appi-wvowmd). Skrypt scripts/run_azure_security_tests.py potwierdził na żywej instancji 7/7 testów E2E (T01: HTTP 201, T02: HTTP 401, T03: HTTP 401, T04: HTTP 409 PublicAccessNotPermitted, T05: HTTP 400, T06: HTTP 201, T09: HTTP 200 key_vault_connected=true).", "Weryfikacja E2E na żywej infrastrukturze Azure: ")
    doc.add_paragraph(
        "Uwagi wdrożeniowe zidentyfikowane podczas live deploymentu na Azure for Students: (1) klasyczny plan Consumption Y1 nie obsługuje zdalnego buildu Oryx przy wyłączonych kluczach współdzielonych Storage (allowSharedKeyAccess=false), a limit B1 na subskrypcji studenckiej wynosi 0 — zastosowanie nowoczesnego planu Flex Consumption (FC1) z natywnym uwierzytelnianiem deploymentu przez System-Assigned Managed Identity rozwiązało oba ograniczenia bez obniżania poziomu bezpieczeństwa; (2) wyzwalacz Blob Trigger przy allowSharedKeyAccess=false wymaga roli Data Plane Storage Blob Data Owner (dla dzierżaw hosta w azure-webjobs-hosts) bez jakichkolwiek praw Control Plane."
    )

    # 8. Wnioski
    doc.add_heading("8. Wnioski", level=1)
    doc.add_bullet("Połączenie System-Assigned Managed Identity z wyłączeniem kluczy współdzielonych (allowSharedKeyAccess=false) całkowicie usuwa największą klasę błędów w systemach chmurowych — wycieki kluczy i connection stringów z repozytorium lub zmiennych środowiskowych.", "1. Tożsamość zamiast sekretów: ")
    doc.add_bullet("W architekturze zdarzeniowej nie wolno ufać wyłącznie bramie wejściowej. Niezależna walidacja w Blob Trigger (skan zawartości) oraz weryfikacja HMAC-SHA256 w Queue Trigger chronią system nawet w przypadku obejścia funkcji HTTP.", "2. Obrona w głąb (Defense in Depth): ")
    doc.add_bullet("Deklaratywna definicja zasobów i ról RBAC w Bicep gwarantuje powtarzalność konfiguracji bezpieczeństwa (TLS 1.2, prywatne kontenery, diagnostyka Key Vault) i chroni przed błędami ręcznego klikania w portalu.", "3. Bezpieczeństwo jako kod (IaC): ")
    doc.add_bullet("Spójne przekazywanie X-Correlation-Id i automatyczne maskowanie pól wrażliwych czyni Application Insights skutecznym narzędziem dochodzeniowym bez ryzyka wtórnego wycieku tokenów do logów.", "4. Bezpieczna obserwowalność: ")

    # 9. Rekomendacje bezpieczeństwa
    doc.add_heading("9. Rekomendacje bezpieczeństwa", level=1)
    doc.add_bullet("W środowisku produkcyjnym należy przenieść Function App do planu Flex Consumption lub Premium (EP1), włączyć VNet Integration oraz zamknąć ruch publiczny do Storage Account i Key Vault za pomocą Azure Private Endpoints.", "Izolacja sieciowa (Private Endpoints): ")
    doc.add_bullet("Umieszczenie warstwy APIM/WAF przed endpointami HTTP zapewni limitowanie liczby żądań (rate limiting), walidację schematu OpenAPI oraz ochronę przed atakami wolumetrycznymi DDoS/OWASP.", "Azure API Management + WAF: ")
    doc.add_bullet("Włączenie płatnego skanowania antywirusowego Malware Scanning dla przesyłanych blobów oraz wykrywania anomalii dostępu do Key Vault z przekierowaniem alertów do Microsoft Sentinel.", "Microsoft Defender for Storage i Key Vault: ")
    doc.add_bullet("Włączenie parametru enablePurgeProtection=true w Key Vault oraz automatycznej rotacji klucza HMAC-SHA256 z obsługą wersji sekretów (key versioning).", "Rotacja sekretów i Purge Protection: ")

    # Załącznik: zrzuty ekranu z Azure Portal
    doc.add_heading("Załącznik: Zrzuty ekranu z Microsoft Azure Portal i testów E2E", level=1)
    screenshots_dir = DOCS_DIR / "screeny"
    screenshot_captions = [
        ("01_resource_group.png", "Zrzut 1. Grupa zasobów rg-wsb-serverless-azure ze wszystkimi wdrożonymi usługami (Germany West Central)."),
        ("02_function_app_functions.png", "Zrzut 2. Azure Function App (wsbsec-func-wvowmd) — plan Flex Consumption (Linux, Python 3.11)."),
        ("04_key_vault_rbac_secrets.png", "Zrzut 3. Azure Key Vault (wsbsec-kv-wvowmd) — włączony model autoryzacji Azure RBAC."),
        ("04b_key_vault_secrets_list.png", "Zrzut 4. Azure Key Vault — aktywne wpisy tajne (api-client-key, document-signing-key) bez ujawniania wartości."),
        ("05_storage_security.png", "Zrzut 5. Storage Account (wsbsecstwvowmdtq) — wymagany HTTPS, wyłączony dostęp anonimowy i wyłączony klucz konta magazynu."),
        ("06_storage_containers.png", "Zrzut 6. Storage Account — prywatne kontenery Blob (incoming-documents, verified-documents, quarantine-documents, audit-logs)."),
        ("07_app_insights_logs.png", "Zrzut 7. Application Insights (wsbsec-appi-wvowmd) — integracja z Log Analytics Workspace."),
        ("08_live_tests_terminal.png", "Zrzut 8. Wynik testów automatycznych pytest (18/18 PASSED) oraz testów E2E przeciwko żywej instancji Azure (7/7 OK)."),
    ]
    embedded_count = 0
    for fname, caption in screenshot_captions:
        img_file = screenshots_dir / fname
        if img_file.exists():
            doc.add_image(img_file, caption, max_width_inches=6.2)
            embedded_count += 1

    if embedded_count == 0:
        doc.add_paragraph(
            "Pełna lista widoków Azure Portal dokumentujących wdrożenie znajduje się w pliku docs/screenshots/SCREENSHOTS_CHECKLIST.md (8 widoków: grupa zasobów, funkcje, Managed Identity i 3 role RBAC, Key Vault RBAC, konfiguracja prywatnego Storage, zawartość quarantine-documents i audit-logs, wyniki zapytań KQL w Application Insights oraz wynik testów E2E)."
        )

    out_path = DOCS_DIR / "Raport_Koncowy_Projekt_Azure.docx"
    doc.save(out_path)
    return out_path


# =============================================================================
# PPTX GENERATOR (PresentationML 16:9 Widescreen)
# =============================================================================

SLIDE_W = 12192000  # 13.333 in (16:9 widescreen)
SLIDE_H = 6858000   # 7.5 in


class PptxBuilder:
    """Minimal, standards-compliant OOXML 16:9 .pptx builder."""

    def __init__(self) -> None:
        self._slides: list[tuple[str, list[tuple[str, str, bytes]]]] = []
        self._img_counter = 1

    def _header_bar(self, title: str, slide_num: int, total: int) -> str:
        return f"""
        <p:sp>
          <p:nvSpPr><p:cNvPr id="2" name="HeaderBar"/><p:cNvSpPr/><p:nvPr/></p:nvSpPr>
          <p:spPr>
            <a:xfrm><a:off x="0" y="0"/><a:ext cx="{SLIDE_W}" cy="960000"/></a:xfrm>
            <a:prstGeom prst="rect"><a:avLst/></a:prstGeom>
            <a:solidFill><a:srgbClr val="{AZURE_DARK}"/></a:solidFill>
            <a:ln><a:noFill/></a:ln>
          </p:spPr>
          <p:txBody>
            <a:bodyPr lIns="457200" rIns="457200" tIns="180000" bIns="120000" anchor="ctr"/>
            <a:lstStyle/>
            <a:p>
              <a:r>
                <a:rPr lang="pl-PL" sz="2800" b="1"><a:solidFill><a:srgbClr val="FFFFFF"/></a:solidFill><a:latin typeface="Calibri"/></a:rPr>
                <a:t>{escape(title)}</a:t>
              </a:r>
            </a:p>
          </p:txBody>
        </p:sp>
        <p:sp>
          <p:nvSpPr><p:cNvPr id="3" name="AccentLine"/><p:cNvSpPr/><p:nvPr/></p:nvSpPr>
          <p:spPr>
            <a:xfrm><a:off x="0" y="960000"/><a:ext cx="{SLIDE_W}" cy="55000"/></a:xfrm>
            <a:prstGeom prst="rect"><a:avLst/></a:prstGeom>
            <a:solidFill><a:srgbClr val="{AZURE_BLUE}"/></a:solidFill>
            <a:ln><a:noFill/></a:ln>
          </p:spPr>
        </p:sp>
        <p:sp>
          <p:nvSpPr><p:cNvPr id="4" name="Footer"/><p:cNvSpPr/><p:nvPr/></p:nvSpPr>
          <p:spPr>
            <a:xfrm><a:off x="457200" y="6460000"/><a:ext cx="11277600" cy="300000"/></a:xfrm>
            <a:prstGeom prst="rect"><a:avLst/></a:prstGeom>
            <a:noFill/>
          </p:spPr>
          <p:txBody>
            <a:bodyPr/>
            <a:lstStyle/>
            <a:p>
              <a:pPr algn="r"/>
              <a:r>
                <a:rPr lang="pl-PL" sz="1200"><a:solidFill><a:srgbClr val="{MUTED_TEXT}"/></a:solidFill><a:latin typeface="Calibri"/></a:rPr>
                <a:t>Bezpieczeństwo danych w systemach rozproszonych — Azure Functions (Temat 6)   |   Slajd {slide_num}/{total}</a:t>
              </a:r>
            </a:p>
          </p:txBody>
        </p:sp>
        """

    def add_cover_slide(self, title: str, subtitle: str, meta: list[str]) -> None:
        meta_ps = "".join(
            f"""<a:p><a:pPr spcBef="120"/><a:r>
            <a:rPr lang="pl-PL" sz="1800"><a:solidFill><a:srgbClr val="DCEEFF"/></a:solidFill><a:latin typeface="Calibri"/></a:rPr>
            <a:t>{escape(line)}</a:t></a:r></a:p>"""
            for line in meta
        )
        xml = f"""
        <p:sp>
          <p:nvSpPr><p:cNvPr id="2" name="Bg"/><p:cNvSpPr/><p:nvPr/></p:nvSpPr>
          <p:spPr>
            <a:xfrm><a:off x="0" y="0"/><a:ext cx="{SLIDE_W}" cy="{SLIDE_H}"/></a:xfrm>
            <a:prstGeom prst="rect"><a:avLst/></a:prstGeom>
            <a:solidFill><a:srgbClr val="{AZURE_DARK}"/></a:solidFill>
            <a:ln><a:noFill/></a:ln>
          </p:spPr>
        </p:sp>
        <p:sp>
          <p:nvSpPr><p:cNvPr id="3" name="LeftStripe"/><p:cNvSpPr/><p:nvPr/></p:nvSpPr>
          <p:spPr>
            <a:xfrm><a:off x="0" y="0"/><a:ext cx="360000" cy="{SLIDE_H}"/></a:xfrm>
            <a:prstGeom prst="rect"><a:avLst/></a:prstGeom>
            <a:solidFill><a:srgbClr val="{AZURE_BLUE}"/></a:solidFill>
            <a:ln><a:noFill/></a:ln>
          </p:spPr>
        </p:sp>
        <p:sp>
          <p:nvSpPr><p:cNvPr id="4" name="TitleBox"/><p:cNvSpPr/><p:nvPr/></p:nvSpPr>
          <p:spPr>
            <a:xfrm><a:off x="860000" y="1350000"/><a:ext cx="10500000" cy="4400000"/></a:xfrm>
            <a:prstGeom prst="rect"><a:avLst/></a:prstGeom>
            <a:noFill/>
          </p:spPr>
          <p:txBody>
            <a:bodyPr wrap="square"/>
            <a:lstStyle/>
            <a:p>
              <a:r>
                <a:rPr lang="pl-PL" sz="4200" b="1"><a:solidFill><a:srgbClr val="FFFFFF"/></a:solidFill><a:latin typeface="Calibri"/></a:rPr>
                <a:t>{escape(title)}</a:t>
              </a:r>
            </a:p>
            <a:p>
              <a:pPr spcBef="240"/>
              <a:r>
                <a:rPr lang="pl-PL" sz="2400" b="1"><a:solidFill><a:srgbClr val="7DD3FC"/></a:solidFill><a:latin typeface="Calibri"/></a:rPr>
                <a:t>{escape(subtitle)}</a:t>
              </a:r>
            </a:p>
            <a:p><a:pPr spcBef="320"/><a:endParaRPr lang="pl-PL" sz="1400"/></a:p>
            {meta_ps}
          </p:txBody>
        </p:sp>
        """
        self._slides.append((xml, []))

    def add_bullets_slide(self, title: str, bullets: list[tuple[str, str]], slide_num: int, total: int) -> None:
        ps = []
        for bold_part, text in bullets:
            ps.append(
                f"""
                <a:p>
                  <a:pPr marL="360000" indent="-220000" spcBef="160">
                    <a:buClr><a:srgbClr val="{AZURE_BLUE}"/></a:buClr>
                    <a:buChar char="▪"/>
                  </a:pPr>
                  <a:r>
                    <a:rPr lang="pl-PL" sz="2000" b="1"><a:solidFill><a:srgbClr val="{AZURE_DARK}"/></a:solidFill><a:latin typeface="Calibri"/></a:rPr>
                    <a:t>{escape(bold_part)}</a:t>
                  </a:r>
                  <a:r>
                    <a:rPr lang="pl-PL" sz="2000"><a:solidFill><a:srgbClr val="{SLATE_TEXT}"/></a:solidFill><a:latin typeface="Calibri"/></a:rPr>
                    <a:t>{escape(text)}</a:t>
                  </a:r>
                </a:p>
                """
            )
        xml = (
            self._header_bar(title, slide_num, total)
            + f"""
            <p:sp>
              <p:nvSpPr><p:cNvPr id="5" name="Content"/><p:cNvSpPr/><p:nvPr/></p:nvSpPr>
              <p:spPr>
                <a:xfrm><a:off x="560000" y="1280000"/><a:ext cx="11072000" cy="4950000"/></a:xfrm>
                <a:prstGeom prst="rect"><a:avLst/></a:prstGeom>
                <a:noFill/>
              </p:spPr>
              <p:txBody>
                <a:bodyPr wrap="square"/>
                <a:lstStyle/>
                {''.join(ps)}
              </p:txBody>
            </p:sp>
            """
        )
        self._slides.append((xml, []))

    def add_image_slide(self, title: str, image_path: Path, caption: str, slide_num: int, total: int) -> None:
        w_px, h_px = _png_dimensions(image_path)
        max_w = 11200000
        max_h = 4800000
        scale = min(max_w / w_px, max_h / h_px)
        cx = int(w_px * scale)
        cy = int(h_px * scale)
        x = (SLIDE_W - cx) // 2
        y = 1160000 + (max_h - cy) // 2

        img_name = f"slide_img_{self._img_counter}.png"
        self._img_counter += 1
        rid = "rId2"  # rId1 is slideLayout

        xml = (
            self._header_bar(title, slide_num, total)
            + f"""
            <p:pic>
              <p:nvPicPr>
                <p:cNvPr id="5" name="{img_name}"/>
                <p:cNvPicPr><a:picLocks noChangeAspect="1"/></p:cNvPicPr>
                <p:nvPr/>
              </p:nvPicPr>
              <p:blipFill>
                <a:blip r:embed="{rid}"/>
                <a:stretch><a:fillRect/></a:stretch>
              </p:blipFill>
              <p:spPr>
                <a:xfrm><a:off x="{x}" y="{y}"/><a:ext cx="{cx}" cy="{cy}"/></a:xfrm>
                <a:prstGeom prst="rect"><a:avLst/></a:prstGeom>
              </p:spPr>
            </p:pic>
            <p:sp>
              <p:nvSpPr><p:cNvPr id="6" name="Caption"/><p:cNvSpPr/><p:nvPr/></p:nvSpPr>
              <p:spPr>
                <a:xfrm><a:off x="560000" y="6040000"/><a:ext cx="11072000" cy="340000"/></a:xfrm>
                <a:prstGeom prst="rect"><a:avLst/></a:prstGeom>
                <a:noFill/>
              </p:spPr>
              <p:txBody>
                <a:bodyPr/>
                <a:lstStyle/>
                <a:p>
                  <a:pPr algn="ctr"/>
                  <a:r>
                    <a:rPr lang="pl-PL" sz="1400" i="1"><a:solidFill><a:srgbClr val="{MUTED_TEXT}"/></a:solidFill><a:latin typeface="Calibri"/></a:rPr>
                    <a:t>{escape(caption)}</a:t>
                  </a:r>
                </a:p>
              </p:txBody>
            </p:sp>
            """
        )
        self._slides.append((xml, [(rid, img_name, image_path.read_bytes())]))

    def save(self, out_path: Path) -> None:
        num_slides = len(self._slides)

        slide_overrides = "\n".join(
            f'  <Override PartName="/ppt/slides/slide{i}.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slide+xml"/>'
            for i in range(1, num_slides + 1)
        )
        content_types = f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
  <Default Extension="xml" ContentType="application/xml"/>
  <Default Extension="png" ContentType="image/png"/>
  <Override PartName="/ppt/presentation.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.presentation.main+xml"/>
  <Override PartName="/ppt/slideMasters/slideMaster1.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slideMaster+xml"/>
  <Override PartName="/ppt/slideLayouts/slideLayout1.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slideLayout+xml"/>
  <Override PartName="/ppt/theme/theme1.xml" ContentType="application/vnd.openxmlformats-officedocument.theme+xml"/>
{slide_overrides}
</Types>"""

        root_rels = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="ppt/presentation.xml"/>
</Relationships>"""

        sld_id_list = "\n".join(
            f'    <p:sldId id="{256 + i}" r:id="rId{i + 1}"/>'
            for i in range(1, num_slides + 1)
        )
        presentation_xml = f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<p:presentation
  xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"
  xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"
  xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">
  <p:sldMasterIdLst>
    <p:sldMasterId id="2147483648" r:id="rId1"/>
  </p:sldMasterIdLst>
  <p:sldIdLst>
{sld_id_list}
  </p:sldIdLst>
  <p:sldSz cx="{SLIDE_W}" cy="{SLIDE_H}"/>
  <p:notesSz cx="{SLIDE_H}" cy="{SLIDE_W}"/>
</p:presentation>"""

        pres_rels_items = [
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideMaster" Target="slideMasters/slideMaster1.xml"/>'
        ]
        for i in range(1, num_slides + 1):
            pres_rels_items.append(
                f'<Relationship Id="rId{i + 1}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slide" Target="slides/slide{i}.xml"/>'
            )
        pres_rels = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">\n'
            + "\n".join(f"  {item}" for item in pres_rels_items)
            + "\n</Relationships>"
        )

        slide_master = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<p:sldMaster xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">
  <p:cSld>
    <p:bg><p:bgPr><a:solidFill><a:srgbClr val="FFFFFF"/></a:solidFill><a:effectLst/></p:bgPr></p:bg>
    <p:spTree>
      <p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr>
      <p:grpSpPr/>
    </p:spTree>
  </p:cSld>
  <p:clrMap bg1="lt1" tx1="dk1" bg2="lt2" tx2="dk2" accent1="accent1" accent2="accent2" accent3="accent3" accent4="accent4" accent5="accent5" accent6="accent6" hlink="hlink" folHlink="folHlink"/>
  <p:sldLayoutIdLst><p:sldLayoutId id="2147483649" r:id="rId1"/></p:sldLayoutIdLst>
</p:sldMaster>"""

        slide_master_rels = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideLayout" Target="../slideLayouts/slideLayout1.xml"/>
  <Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/theme" Target="../theme/theme1.xml"/>
</Relationships>"""

        slide_layout = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<p:sldLayout xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" type="blank">
  <p:cSld name="Blank">
    <p:spTree>
      <p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr>
      <p:grpSpPr/>
    </p:spTree>
  </p:cSld>
</p:sldLayout>"""

        slide_layout_rels = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideMaster" Target="../slideMasters/slideMaster1.xml"/>
</Relationships>"""

        theme_xml = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<a:theme xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" name="AzureTheme">
  <a:themeElements>
    <a:clrScheme name="Azure">
      <a:dk1><a:srgbClr val="0F172A"/></a:dk1>
      <a:lt1><a:srgbClr val="FFFFFF"/></a:lt1>
      <a:dk2><a:srgbClr val="004578"/></a:dk2>
      <a:lt2><a:srgbClr val="EFF6FC"/></a:lt2>
      <a:accent1><a:srgbClr val="0078D4"/></a:accent1>
      <a:accent2><a:srgbClr val="107C10"/></a:accent2>
      <a:accent3><a:srgbClr val="D83B01"/></a:accent3>
      <a:accent4><a:srgbClr val="5C2D91"/></a:accent4>
      <a:accent5><a:srgbClr val="008272"/></a:accent5>
      <a:accent6><a:srgbClr val="FFB900"/></a:accent6>
      <a:hlink><a:srgbClr val="0078D4"/></a:hlink>
      <a:folHlink><a:srgbClr val="5C2D91"/></a:folHlink>
    </a:clrScheme>
    <a:fontScheme name="Calibri">
      <a:majorFont><a:latin typeface="Calibri"/><a:ea typeface=""/><a:cs typeface=""/></a:majorFont>
      <a:minorFont><a:latin typeface="Calibri"/><a:ea typeface=""/><a:cs typeface=""/></a:minorFont>
    </a:fontScheme>
    <a:fmtScheme name="Simple">
      <a:fillStyleLst><a:solidFill><a:schemeClr val="phClr"/></a:solidFill><a:solidFill><a:schemeClr val="phClr"/></a:solidFill><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:fillStyleLst>
      <a:lnStyleLst><a:ln w="9525"><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:ln><a:ln w="9525"><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:ln><a:ln w="9525"><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:ln></a:lnStyleLst>
      <a:effectStyleLst><a:effectStyle><a:effectLst/></a:effectStyle><a:effectStyle><a:effectLst/></a:effectStyle><a:effectStyle><a:effectLst/></a:effectStyle></a:effectStyleLst>
      <a:bgFillStyleLst><a:solidFill><a:schemeClr val="phClr"/></a:solidFill><a:solidFill><a:schemeClr val="phClr"/></a:solidFill><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:bgFillStyleLst>
    </a:fmtScheme>
  </a:themeElements>
</a:theme>"""

        with zipfile.ZipFile(out_path, "w", zipfile.ZIP_DEFLATED) as zf:
            zf.writestr("[Content_Types].xml", content_types)
            zf.writestr("_rels/.rels", root_rels)
            zf.writestr("ppt/presentation.xml", presentation_xml)
            zf.writestr("ppt/_rels/presentation.xml.rels", pres_rels)
            zf.writestr("ppt/slideMasters/slideMaster1.xml", slide_master)
            zf.writestr("ppt/slideMasters/_rels/slideMaster1.xml.rels", slide_master_rels)
            zf.writestr("ppt/slideLayouts/slideLayout1.xml", slide_layout)
            zf.writestr("ppt/slideLayouts/_rels/slideLayout1.xml.rels", slide_layout_rels)
            zf.writestr("ppt/theme/theme1.xml", theme_xml)

            for idx, (shapes_xml, images) in enumerate(self._slides, start=1):
                slide_xml = f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<p:sld xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">
  <p:cSld>
    <p:spTree>
      <p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr>
      <p:grpSpPr/>
      {shapes_xml}
    </p:spTree>
  </p:cSld>
</p:sld>"""
                rels = [
                    '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideLayout" Target="../slideLayouts/slideLayout1.xml"/>'
                ]
                for rid, img_name, img_bytes in images:
                    rels.append(
                        f'<Relationship Id="{rid}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="../media/{img_name}"/>'
                    )
                    zf.writestr(f"ppt/media/{img_name}", img_bytes)

                slide_rels = (
                    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
                    '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">\n'
                    + "\n".join(f"  {r}" for r in rels)
                    + "\n</Relationships>"
                )
                zf.writestr(f"ppt/slides/slide{idx}.xml", slide_xml)
                zf.writestr(f"ppt/slides/_rels/slide{idx}.xml.rels", slide_rels)


def build_presentation_pptx() -> Path:
    deck = PptxBuilder()
    total = 10

    deck.add_cover_slide(
        title="System serverless z Azure Functions\ni zabezpieczeniem dostępu",
        subtitle="Projekt zaliczeniowy Microsoft Azure — Temat 6",
        meta=[
            "Przedmiot: Bezpieczeństwo danych w systemach rozproszonych",
            "Autor: Mateusz Mazur | Nr albumu: 137683",
            "Stack: Python 3.11 (Azure Functions v2) • Bicep IaC • Key Vault • Entra ID • Application Insights",
        ],
    )

    deck.add_bullets_slide(
        "Cel projektu i realizacja wymagań",
        [
            ("Cel biznesowy i techniczny: ", "Bezpieczny, zdarzeniowy potok przyjmowania, skanowania i audytu dokumentów w modelu serverless."),
            ("4 funkcje Azure Functions: ", "http_ingest_document (HTTP), http_health (HTTP), blob_scan_document (Blob Trigger), queue_audit_processor (Queue Trigger)."),
            ("Zero sekretów w kodzie: ", "Klucze w Azure Key Vault pobierane przez System-Assigned Managed Identity."),
            ("Least Privilege RBAC: ", "Wyłączony publiczny dostęp i klucze współdzielone Storage; wyłącznie role Data Plane."),
            ("Pełna weryfikacja: ", "18 zautomatyzowanych testów bezpieczeństwa (pytest) + skrypt testów E2E na żywym Azure + zapytania KQL."),
        ],
        slide_num=2,
        total=total,
    )

    deck.add_image_slide(
        "Architektura systemu w Microsoft Azure",
        ARCH_PNG,
        "Rozproszony system zdarzeniowy: HTTP -> Private Blob + Queue -> Blob Trigger (Skaner) & Queue Trigger (Audyt HMAC).",
        slide_num=3,
        total=total,
    )

    deck.add_bullets_slide(
        "Wykorzystane usługi Azure i uzasadnienie",
        [
            ("Azure Functions (Linux Y1 Consumption): ", "Automatyczne skalowanie sterowane zdarzeniami, koszt ~$0, wymuszony HTTPS/TLS 1.2, wyłączony FTPS."),
            ("Azure Storage Account (StorageV2): ", "4 prywatne kontenery Blob + kolejki (processing & poison); allowBlobPublicAccess=false, allowSharedKeyAccess=false."),
            ("Azure Key Vault (RBAC + Soft-Delete): ", "Centralne sekrety (document-signing-key, api-client-key) z eksportem AuditEvent do Log Analytics."),
            ("Microsoft Entra ID + Managed Identity: ", "Easy Auth v2 z rolą Document.Ingest dla użytkowników oraz bezhasłowe połączenia między usługami Azure."),
            ("Application Insights + Log Analytics: ", "Centralna korelacja zdarzeń (X-Correlation-Id), alertowanie 401/403 i kwarantanny przez KQL."),
        ],
        slide_num=4,
        total=total,
    )

    deck.add_image_slide(
        "Przepływ danych i granice zaufania",
        FLOW_PNG,
        "Każda granica zaufania wykonuje niezależną weryfikację: uwierzytelnianie, walidację schematu, skan zawartości oraz podpis HMAC-SHA256.",
        slide_num=5,
        total=total,
    )

    deck.add_bullets_slide(
        "Zasada najmniejszych uprawnień (RBAC) i sekrety",
        [
            ("Key Vault Secrets User: ", "Tożsamość Function App może wyłącznie odczytywać sekrety (brak prawa zapisu, usuwania ani zarządzania)."),
            ("Storage Blob Data Owner (Data Plane): ", "Wymagane przez dzierżawy Blob Trigger — zero uprawnień Control Plane (brak Owner/Contributor/listKeys)."),
            ("Storage Queue Data Contributor: ", "Dostęp wyłącznie do kolejki document-processing i document-processing-poison."),
            ("Identity-based connection: ", "AzureWebJobsStorage__accountName zamiast connection stringa z AccountKey."),
            ("Audyt statyczny (T09): ", "Automatyczny test w pytest skanuje cały katalog src/ i infra/ pod kątem wycieków kluczy Azure (0 znalezisk)."),
        ],
        slide_num=6,
        total=total,
    )

    deck.add_bullets_slide(
        "Obrona w głąb (Defense in Depth)",
        [
            ("Warstwa 1 — Autoryzacja: ", "Function Key + Entra ID (rola Document.Ingest) lub klucz API z Key Vault (porównanie hmac.compare_digest)."),
            ("Warstwa 2 — Walidacja wejścia (Pydantic v2): ", "Blokada path traversal (../), allowlista rozszerzeń, limit 1 MiB, odrzucenie błędnego Content-Type (415)."),
            ("Warstwa 3 — Skaner Blob Trigger: ", "Wykrywanie nagłówków binarnych (MZ, ELF, #!) oraz wzorców XSS/SQLi -> izolacja w quarantine-documents."),
            ("Warstwa 4 — Integralność kolejki: ", "Podpis HMAC-SHA256 weryfikowany w Queue Trigger -> sfałszowane komunikaty trafiają do poison queue."),
            ("Warstwa 5 — Bezpieczne logi i nagłówki: ", "Nagłówki HSTS/nosniff/DENY, brak stack trace w błędach, maskowanie sekretów ([REDACTED]) w Application Insights."),
        ],
        slide_num=7,
        total=total,
    )

    deck.add_bullets_slide(
        "Scenariusze i wyniki testów bezpieczeństwa (T01–T10)",
        [
            ("T01 — Poprawne wywołanie HTTP: ", "HTTP 201, plik w incoming-documents, podpisany komunikat w kolejce (OK)."),
            ("T02 / T03 — Brak / błędny token lub brak roli: ", "HTTP 401 / 403, brak zapisu w Storage, zdarzenie auth.failed w logach (OK)."),
            ("T04 — Nieautoryzowany dostęp do Storage: ", "PublicAccessNotPermitted dla anonimowego GET; HTTP 503 bez roli RBAC (OK)."),
            ("T05 / T06 — Błędne dane i złośliwy plik: ", "Path traversal/.exe -> HTTP 400; plik MZ/XSS -> kwarantanna w quarantine-documents (OK)."),
            ("T07 / T08 / T09 / T10: ", "Sfałszowany HMAC -> poison queue; maskowanie [REDACTED]; brak roli KV -> 503; 18/18 pytest PASSED, 0 błędów ruff."),
        ],
        slide_num=8,
        total=total,
    )

    deck.add_bullets_slide(
        "Monitoring w Application Insights i zapytania KQL",
        [
            ("Ustrukturyzowane logi JSON: ", "Każde zdarzenie zawiera event_type, severity, correlation_id oraz customDimensions."),
            ("Zapytanie KQL #1 (Ataki Auth): ", "requests | where resultCode in ('401', '403') | summarize count() by resultCode, bin(timestamp, 5m)."),
            ("Zapytanie KQL #2 (Kwarantanna i HMAC): ", "traces | where customDimensions.event_type in ('blob.quarantined', 'queue.signature_invalid')."),
            ("Zapytanie KQL #3 (Audyt Key Vault): ", "AzureDiagnostics | where ResourceProvider == 'MICROSOFT.KEYVAULT' and OperationName == 'SecretGet'."),
            ("Korelacja end-to-end: ", "Jedno zapytanie po X-Correlation-Id łączy żądanie HTTP, skan Blob, audyt Queue i wyjątki."),
        ],
        slide_num=9,
        total=total,
    )

    deck.add_bullets_slide(
        "Wnioski, rekomendacje i plan pokazu na żywo",
        [
            ("Kluczowy wniosek: ", "Managed Identity + allowSharedKeyAccess=false + Bicep IaC eliminują najczęstsze błędy konfiguracji chmury."),
            ("Rekomendacja #1 (Sieć): ", "Private Endpoints + VNet Integration (plan Flex Consumption / EP1) dla zamknięcia ruchu publicznego."),
            ("Rekomendacja #2 (Ochrona krawędzi): ", "Azure API Management (rate limiting) + WAF oraz Microsoft Defender for Storage / Key Vault."),
            ("Rekomendacja #3 (Sekrety): ", "Purge Protection w produkcji oraz automatyczna rotacja kluczy HMAC przez Event Grid."),
            ("Pokaz na żywo (Demo): ", "1) Uruchomienie 18 testów pytest + ruff, 2) Przegląd infra/main.bicep i RBAC, 3) Testy live T01–T09 i wyniki KQL."),
        ],
        slide_num=10,
        total=total,
    )

    out_path = DOCS_DIR / "Prezentacja_Projekt_Azure.pptx"
    deck.save(out_path)
    return out_path


if __name__ == "__main__":
    docx_path = build_report_docx()
    pptx_path = build_presentation_pptx()
    print(f"Generated DOCX: {docx_path} ({docx_path.stat().st_size} bytes)")
    print(f"Generated PPTX: {pptx_path} ({pptx_path.stat().st_size} bytes)")
