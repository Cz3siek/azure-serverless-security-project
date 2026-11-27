# Raport z testów bezpieczeństwa

Data wykonania: 2026-11-27  
Środowisko weryfikacji automatycznej: Python 3.14.3, pytest 9.0.2, ruff 0.15.13 (symulacja z rygorystycznym egzekwowaniem RBAC, plus skrypt E2E `scripts/run_azure_security_tests.py` dla wdrożonej instancji Azure).

## Tabela wyników testów

| ID | Scenariusz | Oczekiwany wynik | Rzeczywisty wynik | Status |
|---|---|---|---|---|
| T01 | Poprawne wywołanie funkcji HTTP z tokenem Entra ID (rola `Document.Ingest`) oraz kluczem API | HTTP 201 Created, zapis w `incoming-documents`, podpisany komunikat w kolejce `document-processing`, log `document.ingested` | HTTP 201 Created, blob i komunikat HMAC utworzone poprawnie, nagłówki bezpieczeństwa obecne | OK |
| T02 | Wywołanie funkcji HTTP bez klucza lub tokenu | Odmowa dostępu HTTP 401 Unauthorized, brak zapisu w Storage, wpis `auth.failed` w logach | HTTP 401 Unauthorized, brak zapisu w Storage, zapisano zdarzenie `WARNING auth.failed` | OK |
| T03 | Wywołanie funkcji HTTP z błędnym kluczem API lub tokenem Entra ID bez roli `Document.Ingest` | Odmowa dostępu HTTP 401 (zły klucz) / HTTP 403 (brak roli) oraz log zdarzenia bezpieczeństwa | HTTP 401 dla błędnego klucza, HTTP 403 dla roli `Viewer.Only`, wpisy `auth.failed` i `auth.forbidden` | OK |
| T04 | Próba dostępu do Storage Account bez uprawnień (anonimowy GET na blob oraz brak roli `Storage Blob Data Contributor`) | Odmowa `PublicAccessNotPermitted` dla GET anonimowego oraz HTTP 503 + log `storage.access_denied` przy braku roli RBAC | Zgłoszono `PublicAccessNotPermitted` oraz HTTP 503 `storage_access_denied` z wpisem w logach | OK |
| T05 | Reakcja funkcji HTTP na błędne dane wejściowe (path traversal `../../etc/passwd.txt`, plik `.exe`, pusty plik, plik > 1 MiB, uszkodzony JSON) | Odrzucenie wszystkich 5 ładunków kodem HTTP 400 Bad Request, brak zapisu w Storage, 5 wpisów `input.validation_failed` | Wszystkie 5 ładunków odrzucone z HTTP 400, zero zapisów w Blob/Queue, 5 wpisów w logach | OK |
| T06 | Reakcja funkcji Blob Trigger na czysty dokument vs złośliwy plik (nagłówek `MZ` udający `.txt` oraz skrypt `<script>`) | Czysty plik -> `verified-documents`; podejrzane pliki -> `quarantine-documents` + alert `blob.quarantined` | Czysty plik przeniesiony do `verified-documents`, pliki `MZ` i XSS przeniesione do `quarantine-documents` z logiem `WARNING` | OK |
| T07 | Reakcja funkcji Queue Trigger na poprawny komunikat HMAC vs sfałszowany podpis / błędny JSON | Poprawny -> zapis audytu w `audit-logs`; sfałszowany/uszkodzony -> błąd `MessageValidationError` i przekierowanie do `document-processing-poison` | Poprawny zapisany w `audit-logs`, sfałszowany i uszkodzony odrzucone z logiem `ERROR` (gotowe do poison queue po 3 próbach) | OK |
| T08 | Zapis zdarzeń i błędów w Application Insights z maskowaniem sekretów | Wszystkie zdarzenia posiadają `correlation_id`, a klucze/tokeny są zastąpione `[REDACTED]` | Zweryfikowano strukturę JSON logów; `x_api_key` i `authorization` zamaskowane jako `[REDACTED]` | OK |
| T09 | Dostęp do sekretów w Key Vault przez Managed Identity bez roli `Key Vault Secrets User` + skan statyczny kodu pod kątem sekretów | Odebranie roli blokuje usługę (HTTP 503, log `keyvault.access_denied`); skan `src/` i `infra/` znajduje 0 sekretów | HTTP 503 `degraded` bez wycieku wartości sekretu, wpis `keyvault.access_denied`, 0 sekretów w repozytorium | OK |
| T10 | Wywołanie z błędnym `Content-Type` (`text/plain`) i weryfikacja nagłówków bezpieczeństwa | HTTP 415 Unsupported Media Type, brak stack trace w odpowiedzi, nagłówki `X-Frame-Options: DENY` i `Strict-Transport-Security` | HTTP 415, brak wycieku śladu stosu, obecne wszystkie nagłówki utwardzające HTTP | OK |

## Podsumowanie wykonania testów automatycznych

- **Liczba testów jednostkowych i bezpieczeństwa (`pytest`)**: 18 / 18 PASSED (100%).
- **Analiza statyczna bezpieczeństwa i jakości (`ruff` z regułami Bandit `S`)**: 0 błędów.
- **Testy E2E na żywej infrastrukturze Azure**: skrypt `scripts/run_azure_security_tests.py` automatyzuje wykonanie T01–T06 oraz T09 przeciwko wdrożonej grupie zasobów `rg-wsb-serverless-sec`.
