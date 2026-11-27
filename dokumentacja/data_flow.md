# Opis przepływu danych i granic zaufania

System realizuje bezpieczny, zdarzeniowy potok przetwarzania dokumentów w architekturze serverless na platformie Microsoft Azure.

![Diagram przepływu danych](diagram_przeplywu_danych.png)

## 1. Etapy przepływu danych (ścieżka pozytywna)

1. **Przyjęcie żądania (`http_ingest_document`, `POST /api/documents`)**
   - Klient wysyła żądanie HTTPS (minimum TLS 1.2) z nagłówkiem `Content-Type: application/json`, kluczem funkcji oraz poświadczeniem (nagłówek `X-MS-CLIENT-PRINCIPAL` wstrzykiwany przez Microsoft Entra ID Easy Auth v2 lub `X-Api-Key` weryfikowany względem Key Vault).
   - System przypisuje lub zachowuje identyfikator korelacji `X-Correlation-Id`, co pozwala powiązać wszystkie zdarzenia rozproszone w Application Insights.
   - Model `DocumentUploadRequest` (Pydantic v2) wykonuje ścisłą walidację na granicy systemu: blokuje znaki path traversal (`..`, `/`, `\`), znaki sterujące, niedozwolone rozszerzenia (dozwolone wyłącznie `.txt`, `.json`, `.csv`, `.pdf`, `.md`), puste pliki oraz ładunki powyżej 1 MiB.
2. **Podpis kryptograficzny i zapis w warstwach asynchronicznych**
   - Funkcja pobiera klucz `document-signing-key` z **Azure Key Vault** za pośrednictwem System-Assigned Managed Identity (z pamięcią podręczną TTL 300 s).
   - Plik trafia do prywatnego kontenera `incoming-documents/{document_id}/{filename}`.
   - Metadane dokumentu wraz z sumą kontrolną SHA-256 są podpisywane algorytmem **HMAC-SHA256** i publikowane w kolejce `document-processing`.
   - Klient otrzymuje synchronicznie odpowiedź `201 Created` z `document_id`, `sha256`, `correlation_id` oraz utwardzonymi nagłówkami bezpieczeństwa (`X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Cache-Control: no-store`, `Strict-Transport-Security`).
3. **Automatyczna inspekcja treści (`blob_scan_document`, Blob Trigger)**
   - Pojawienie się nowego pliku w `incoming-documents` automatycznie wyzwala funkcję `blob_scan_document`.
   - Skaner `ContentSecurityScanner` sprawdza nagłówki binarne (magic bytes: `MZ` dla PE/EXE, `\x7fELF`, `#!`, `\xca\xfe\xba\xbe`) oraz wzorce skryptowe/iniekcyjne (`<script>`, `javascript:`, `onerror=`, `DROP TABLE`, `UNION SELECT`).
   - Pliki czyste są przenoszone do kontenera `verified-documents` (zdarzenie `blob.verified`).
   - Pliki podejrzane są izolowane w kontenerze `quarantine-documents`, a zdarzenie ostrzegawcze `blob.quarantined` z listą wykrytych naruszeń trafia do Application Insights.
4. **Weryfikacja integralności i audyt (`queue_audit_processor`, Queue Trigger)**
   - Funkcja odbiera komunikat z kolejki `document-processing`, waliduje schemat JSON i weryfikuje podpis HMAC-SHA256 kluczem z Key Vault.
   - Poprawne komunikaty skutkują zapisaniem niemodyfikowalnego rekordu audytowego JSON w kontenerze `audit-logs/{document_id}.audit.json` (`audit.recorded`).
   - Komunikaty uszkodzone lub sfałszowane (zmodyfikowany nadawca, błędny podpis HMAC) powodują podniesienie kontrolowanego wyjątku `MessageValidationError` i wpis `ERROR` w Application Insights. Po 3 nieudanych próbach (`maxDequeueCount: 3` w `host.json`) środowisko Azure Functions automatycznie przenosi komunikat do kolejki błędów `document-processing-poison`.

## 2. Granice zaufania (Trust Boundaries)

| Granica zaufania | Mechanizm ochronny | Reakcja na naruszenie |
|---|---|---|
| Internet -> Azure Function App | HTTPS-only, TLS 1.2+, Function Key, Entra ID Easy Auth + RBAC rola `Document.Ingest` | `401 Unauthorized` / `403 Forbidden` + wpis `auth.failed` / `auth.forbidden` |
| Dane wejściowe HTTP -> Warstwa domeny | Pydantic v2 (`extra="forbid"`), regex nazwy pliku, allowlista rozszerzeń, limit 1 MiB | `400 Bad Request` / `415 Unsupported Media Type` + wpis `input.validation_failed` |
| Storage `incoming-documents` -> `verified-documents` | Blob Trigger + `ContentSecurityScanner` (inspekcja magic bytes i wzorców ataku) | Przeniesienie do `quarantine-documents` + alert `blob.quarantined` |
| Kolejka `document-processing` -> `audit-logs` | Podpis HMAC-SHA256 z kluczem w Key Vault + walidacja schematu | Odrzucenie komunikatu + routing do `document-processing-poison` + wpis `queue.signature_invalid` |
| Function App -> Key Vault & Storage | System-Assigned Managed Identity + Azure RBAC (brak haseł i kluczy w kodzie) | Odmowa `403` ze strony Azure RM + bezpieczna odpowiedź `503` bez wycieku szczegółów |
| Aplikacja -> Application Insights | `SecurityTelemetry` z automatycznym maskowaniem pól wrażliwych (`[REDACTED]`) | Żaden sekret, token ani klucz nie trafia do logów centralnych |
