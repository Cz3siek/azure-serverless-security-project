# Lista wymaganych zrzutów ekranu z Azure Portal

Po uruchomieniu wdrożenia (`.\infra\deploy.ps1`) oraz testów live (`python scripts\run_azure_security_tests.py ...`), wykonaj poniższe 8 zrzutów ekranu w Azure Portal i zapisz je w tym folderze (`docs/screenshots/`). Następnie wklej je w sekcji załączników lub odpowiednich rozdziałach raportu DOCX.

| Nr | Plik | Widok w Azure Portal | Co ma być widoczne na zrzucie |
|---|---|---|---|
| 1 | `01_resource_group.png` | Resource Groups -> `rg-wsb-serverless-sec` | Lista wszystkich wdrożonych zasobów: Function App, Storage Account, Key Vault, Application Insights, Log Analytics Workspace, App Service Plan |
| 2 | `02_function_app_functions.png` | Function App -> Functions | Widoczne 4 wdrożone funkcje: `http_ingest_document`, `http_health`, `blob_scan_document`, `queue_audit_processor` |
| 3 | `03_managed_identity_rbac.png` | Function App -> Identity -> Azure role assignments | Włączona System-Assigned Managed Identity oraz dokładnie 3 przypisane role Least Privilege (`Key Vault Secrets User`, `Storage Blob Data Owner`, `Storage Queue Data Contributor`) |
| 4 | `04_key_vault_rbac_secrets.png` | Key Vault -> Access configuration & Secrets | Włączony model `Azure role-based access control` oraz lista sekretów (`document-signing-key`, `api-client-key`) bez ujawniania ich wartości |
| 5 | `05_storage_security.png` | Storage Account -> Configuration & Containers | Wyłączone `Allow Blob anonymous access` i `Allow storage account key access`, `Minimum TLS version: Version 1.2`, oraz 4 prywatne kontenery (`incoming`, `verified`, `quarantine`, `audit-logs`) |
| 6 | `06_storage_quarantine_audit.png` | Storage Browser -> `quarantine-documents` i `audit-logs` | Dowód działania potoku: podejrzany plik z testu T06 w kwarantannie oraz plik `*.audit.json` z testu T01 w `audit-logs` |
| 7 | `07_app_insights_kql.png` | Application Insights -> Logs (KQL) | Wynik zapytania KQL z `kql/security_queries.kql` pokazujący odrzucone próby `401/403` oraz zdarzenia `blob.quarantined` i `document.ingested` |
| 8 | `08_live_tests_terminal.png` | Terminal PowerShell | Wynik uruchomienia `pytest` (18/18 PASSED) oraz `scripts/run_azure_security_tests.py` (tabela testów E2E z wszystkimi statusami `OK`) |
