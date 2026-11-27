# Konfiguracja uprawnień i zasada najmniejszych uprawnień (Least Privilege RBAC)

Dokument opisuje dokładną konfigurację ról i uprawnień zastosowaną w projekcie **System serverless z Azure Functions i zabezpieczeniem dostępu (Temat 6)** oraz uzasadnia rezygnację z ról nadmiarowych i kluczy współdzielonych.

## 1. Macierz ról Azure RBAC

| Podmiot (Principal) | Zasób docelowy (Scope) | Przypisana rola RBAC | Dozwolone operacje | Czego CELOWO zabroniono |
|---|---|---|---|---|
| **Function App Managed Identity** (System-Assigned) | Azure Key Vault (`wsbsec-kv-*`) | `Key Vault Secrets User` (`4633458b-17de-408a-b874-0445c86b69e6`) | Wyłącznie odczyt wartości sekretów (`secrets/get`, `secrets/list`) | Tworzenie, modyfikacja, usuwanie sekretów (`Secrets Officer`), zarządzanie kluczami/certyfikatami, zmiana polityk RBAC |
| **Function App Managed Identity** (System-Assigned) | Storage Account (`wsbsecst*`) | `Storage Blob Data Owner` (`b7e6dc6d-f1e8-4753-8033-0f276bb0955b`) | Odczyt/zapis/usuwanie blobów oraz zarządzanie dzierżawami (leases) wymaganymi przez Azure Functions Blob Trigger | Brak uprawnień Control Plane (`Contributor`/`Owner`), brak możliwości pobrania `listKeys` lub zmiany konfiguracji sieciowej Storage |
| **Function App Managed Identity** (System-Assigned) | Storage Account (`wsbsecst*`) | `Storage Queue Data Contributor` (`974c5e8b-45b9-4653-ba55-5f855dd0fb88`) | Dodawanie, odczyt i usuwanie komunikatów w kolejce `document-processing` oraz obsługa `document-processing-poison` | Brak uprawnień do usuwania zasobu Storage, brak dostępu do tabel/udziałów plików |
| **Użytkownik aplikacji (Microsoft Entra ID)** | App Registration (Easy Auth v2) | App Role: `Document.Ingest` | Wywołanie `POST /api/documents` z poprawnym tokenem Entra ID | Dostęp bez roli kończy się `HTTP 403 Forbidden`; użytkownik nie posiada żadnych ról na Storage ani Key Vault |
| **Administrator wdrożenia** | Azure Key Vault (tylko na czas `deploy.ps1`) | `Key Vault Secrets Officer` (tymczasowo) | Jednorazowe zapisanie losowych sekretów podczas provisioningu | Rola powinna zostać odebrana po zakończeniu wdrożenia (zasada JIT — Just-In-Time) |
| **Użytkownik anonimowy (Internet)** | Storage Account / Key Vault / Functions | Brak | Brak — wszystkie zasoby wymagają uwierzytelnienia | `allowBlobPublicAccess: false`, `allowSharedKeyAccess: false`, `auth_level=FUNCTION` |

## 2. Uzasadnienie decyzji architektonicznych

1. **Zero kluczy współdzielonych (`allowSharedKeyAccess: false`)** — W pliku `infra/main.bicep` całkowicie wyłączono autoryzację kluczami konta Storage (Shared Key). Host Azure Functions łączy się z kontem magazynu poprzez ustawienie `AzureWebJobsStorage__accountName` z wykorzystaniem tożsamości zarządzanej (Identity-based connection). Eliminuje to ryzyko wycieku `AccountKey` z konfiguracji aplikacji.
2. **Dlaczego `Storage Blob Data Owner` zamiast `Contributor`?** — Wyzwalacz `Blob Trigger` w Azure Functions v4 zapisuje pliki dzierżaw (blobs leases) w wewnętrznym kontenerze `azure-webjobs-hosts`, co według dokumentacji Microsoft wymaga roli Data Plane `Storage Blob Data Owner`. Rola ta **nie daje** żadnych uprawnień administracyjnych Control Plane (w przeciwieństwie do `Contributor` lub `Storage Account Contributor`).
3. **Model RBAC w Key Vault (`enableRbacAuthorization: true`)** — Zamiast przestarzałych Access Policies zastosowano Azure RBAC, co umożliwia centralny audyt uprawnień, spójne zarządzanie w IaC (Bicep) oraz szczegółowe logowanie w `AzureDiagnostics` (`AuditEvent`).
4. **Dwuwarstwowa ochrona endpointów HTTP** — Funkcje `http_ingest_document` i `http_health` wymagają jednocześnie klucza funkcji Azure (`AuthLevel.FUNCTION`) oraz uwierzytelnienia warstwy aplikacyjnej (token Microsoft Entra ID z rolą `Document.Ingest` lub klucz API przechowywany wyłącznie w Key Vault i porównywany w czasie stałym przez `hmac.compare_digest`).

## 3. Weryfikacja w kodzie IaC (`infra/main.bicep`)

Wszystkie przypisania RBAC są deklaratywne i powtarzalne:
- `assignKvSecretsUser` -> scope: `keyVault`
- `assignStorageBlobDataOwner` -> scope: `storage`
- `assignStorageQueueContributor` -> scope: `storage`

Testy negatywne **T04** oraz **T09** potwierdzają, że odebranie roli RBAC lub próba anonimowego odczytu kończy się natychmiastową odmową dostępu i wpisem zdarzenia bezpieczeństwa w Application Insights.
