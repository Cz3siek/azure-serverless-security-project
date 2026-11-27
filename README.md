# System serverless z Azure Functions i zabezpieczeniem dostępu (Temat 6)

Projekt zaliczeniowy z przedmiotu **Bezpieczeństwo danych w systemach rozproszonych** (Microsoft Azure).  
Rozwiązanie demonstruje bezpieczny, zdarzeniowy potok przetwarzania dokumentów zbudowany na **Azure Functions (Python v2)**, **Azure Storage (Blob + Queue)**, **Azure Key Vault**, **Microsoft Entra ID**, **System-Assigned Managed Identity** oraz **Application Insights / Log Analytics**.

![Diagram architektury](dokumentacja/diagram_architektury.png)

## 1. Zakres i architektura rozwiązania

System składa się z 4 funkcji serverless tworzących rozproszony, wieloetapowy potok przetwarzania zdarzeń:

1. **`http_ingest_document` (`POST /api/documents`)** — punkt wejścia chroniony kluczem funkcji (`AuthLevel.FUNCTION`) oraz warstwą autoryzacji Microsoft Entra ID (Easy Auth v2 z wymaganą rolą `Document.Ingest`) lub kluczem API z Key Vault. Waliduje ładunek (Pydantic v2), zapisuje plik do prywatnego kontenera `incoming-documents` i publikuje komunikat podpisany **HMAC-SHA256** do kolejki `document-processing`.
2. **`blob_scan_document` (Blob Trigger na `incoming-documents/{name}`)** — automatycznie analizuje każdy przesłany plik (wykrywanie nagłówków binarnych `MZ`/`ELF`/`#!` oraz wzorców XSS/SQLi). Pliki bezpieczne trafiają do `verified-documents`, a podejrzane do izolowanego kontenera `quarantine-documents`.
3. **`queue_audit_processor` (Queue Trigger na `document-processing`)** — weryfikuje schemat JSON i podpis HMAC-SHA256 komunikatu (klucz z Key Vault). Poprawne zdarzenia zapisuje jako niemodyfikowalny rekord w `audit-logs`; komunikaty sfałszowane lub uszkodzone kieruje po 3 próbach do kolejki `document-processing-poison`.
4. **`http_health` (`GET /api/health`)** — uwierzytelniony endpoint diagnostyczny potwierdzający łączność Managed Identity z Azure Key Vault bez ujawniania wartości sekretów.

## 2. Kluczowe mechanizmy bezpieczeństwa

- **Zero sekretów w kodzie i repozytorium** — wszystkie sekrety (`document-signing-key`, `api-client-key`) przechowywane są wyłącznie w Azure Key Vault i pobierane przez System-Assigned Managed Identity.
- **Zasada najmniejszych uprawnień (Least Privilege RBAC)** — wyłączone klucze współdzielone Storage (`allowSharedKeyAccess: false`), wyłączony dostęp anonimowy (`allowBlobPublicAccess: false`), przypisane wyłącznie role Data Plane (`Key Vault Secrets User`, `Storage Blob Data Owner`, `Storage Queue Data Contributor`). Szczegóły: [dokumentacja/permissions_matrix.md](dokumentacja/permissions_matrix.md).
- **Walidacja na granicy systemu i kryptograficzna integralność** — Pydantic v2 blokuje path traversal (`../`), niedozwolone rozszerzenia i przekroczenia rozmiaru (1 MiB); komunikaty w kolejce są chronione podpisem HMAC-SHA256.
- **Centralny monitoring bez wycieku sekretów** — ustrukturyzowane logi JSON z `correlation_id` trafiają do Application Insights / Log Analytics, a klasa `SecurityTelemetry` automatycznie maskuje pola wrażliwe (`[REDACTED]`). Gotowe zapytania KQL: [kql/security_queries.kql](kql/security_queries.kql).

## 3. Struktura repozytorium

```text
.
├── src/                                   # Kod Azure Functions (Python v2)
│   ├── function_app.py                    # Definicje 4 funkcji (HTTP, Blob, Queue)
│   ├── host.json                          # Konfiguracja hosta (App Insights, maxDequeueCount=3)
│   ├── requirements.txt                   # Zależności produkcyjne Azure Functions
│   ├── local.settings.json.example        # Bezpieczny szablon zmiennych (bez sekretów)
│   └── app/                               # Warstwa domenowa i bezpieczeństwa
│       ├── config.py                      # Stałe i konfiguracja środowiskowa
│       ├── models.py                      # Walidacja Pydantic v2
│       ├── security.py                    # AuthN/AuthZ, HMAC-SHA256, skaner treści
│       ├── secrets.py                     # Klient Azure Key Vault (Managed Identity + TTL cache)
│       ├── storage.py                     # Brama Blob/Queue (RBAC, bez kluczy konta)
│       ├── telemetry.py                   # Logowanie do Application Insights + redakcja sekretów
│       └── handlers.py                    # Logika orkiestracji wszystkich funkcji
├── infra/                                 # Infrastructure as Code (Bicep)
│   ├── main.bicep                         # Kompletna utwardzona infrastruktura Azure + RBAC
│   ├── main.bicepparam                    # Parametry wdrożenia (region polandcentral)
│   ├── deploy.ps1                         # Automatyczne wdrożenie Azure CLI + Functions
│   └── teardown.ps1                       # Usunięcie grupy zasobów po prezentacji
├── tests/                                 # Zestaw 18 testów automatycznych (pozytywne + negatywne)
├── scripts/
│   ├── run_azure_security_tests.py        # Skrypt testów E2E na żywej infrastrukturze Azure
│   ├── generate_diagrams.py               # Generator diagramów architektury i przepływu danych
│   └── generate_deliverables.py           # Generator raportu DOCX i prezentacji PPTX
├── kql/security_queries.kql               # Zapytania KQL (401/403, kwarantanna, Key Vault audit)
└── dokumentacja/
    ├── diagram_architektury.png           # Diagram architektury rozwiązania
    ├── diagram_przeplywu_danych.png       # Diagram przepływu danych i granic zaufania
    ├── permissions_matrix.md              # Konfiguracja uprawnień RBAC
    ├── data_flow.md                       # Szczegółowy opis przepływu danych
    ├── test_report.md                     # Tabela i wyniki testów bezpieczeństwa
    ├── Raport_Koncowy_Projekt_Azure.docx  # Raport końcowy (zgodny ze strukturą z pkt 4)
    ├── Prezentacja_Projekt_Azure.pptx     # Prezentacja końcowa na obronę projektu
    └── screeny/SCREENSHOTS_CHECKLIST.md
```

## 4. Uruchomienie testów lokalnych (bez ponoszenia kosztów Azure)

```powershell
python -m pytest --cov=app --cov-report=term-missing
ruff check src tests scripts
```

## 5. Wdrożenie na Microsoft Azure i testy E2E

Wymagania wstępne: Azure CLI (`az login`) oraz Azure Functions Core Tools v4 (`func`).

```powershell
# 1. Wdrożenie infrastruktury Bicep, sekretów w Key Vault i kodu Azure Functions
.\infra\deploy.ps1 -ResourceGroup "rg-wsb-serverless-sec" -Location "polandcentral"

# 2. Uruchomienie testów bezpieczeństwa przeciwko żywej instancji Azure
python scripts\run_azure_security_tests.py `
  --function-url "https://<NAZWA_FUNC>.azurewebsites.net" `
  --function-key "<FUNCTION_KEY>" `
  --api-key "<API_CLIENT_KEY_Z_KEY_VAULT>" `
  --storage-account "<NAZWA_STORAGE>"

# 3. Po wykonaniu zrzutów ekranu i obronie: usunięcie zasobów (brak kosztów)
.\infra\teardown.ps1 -ResourceGroup "rg-wsb-serverless-sec"
```

Szczegółowa lista zrzutów ekranu do wykonania w Azure Portal znajduje się w [dokumentacja/screeny/SCREENSHOTS_CHECKLIST.md](dokumentacja/screeny/SCREENSHOTS_CHECKLIST.md).
