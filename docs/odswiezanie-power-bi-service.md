# Automatyczne odświeżanie GPW Publiczny

[Otwórz raport w Power BI](https://app.powerbi.com/view?r=eyJrIjoiN2JjYzQzNTktMWQ3NC00ZmNlLTg1NDAtNjM3ZjI0ZDJlMTU2IiwidCI6IjU1MjViMTZiLTI0NTUtNDVhMy04YzhiLTVmYTE4NDcwMGJjYiJ9)

Zadanie `GPW-Publiczny-Daily` uruchamia się codziennie o 07:00 czasu lokalnego. Aktualizuje istniejący model semantyczny, dzięki czemu odbiorcy korzystają z tego samego linku. Komputer musi być włączony, użytkownik zalogowany w Windows, a osobista brama danych dostępna przez internet.

## Przebieg aktualizacji

1. **Pobranie.** Harmonogram zadań Windows uruchamia lokalny skrypt PowerShell. Blokada pliku zapobiega równoległym aktualizacjom. Python sprawdza komunikaty GPW i katalog OAM KNF, pobiera oczekujące dokumenty i zapisuje wyniki w SQLite.
2. **Przeliczenie.** Po przetworzeniu raportów skrypt tworzy roboczą kopię bazy i odtwarza dane finansowe. Jeśli kolejka jest pusta, porównuje cały katalog publikacji z poprzednim eksportem. Przy zgodności ponownie waliduje ten eksport oraz przelicza pokrycie miar i kontrole rachunkowe.
3. **Kontrola.** Skrypt sprawdza unikalność okresów, powiązania ze spółkami i źródłami, zgodność rekonstrukcji kwartalnej oraz tożsamości finansowe. Po zatwierdzeniu przygotowuje siedem plików CSV, sprawdza nagłówki i obecność danych, a następnie zastępuje pliki czytane przez bramę. Katalog źródeł zawiera jedynie identyfikatory i adresy URL.
4. **Odświeżenie.** Po udanym eksporcie PowerShell pobiera token z szyfrowanej pamięci MSAL przez `AcquireTokenSilent`, sprawdza nazwę modelu i wysyła żądanie `POST /v1.0/myorg/datasets/{datasetId}/refreshes`. Power BI Service odczytuje pliki przez bramę osobistą.
5. **Potwierdzenie.** Co 15 sekund skrypt sprawdza najnowszy wpis w historii odświeżeń. Wymaga nowego identyfikatora żądania i statusu `Completed`. Błąd eksportu zatrzymuje cykl przed wywołaniem API. Błąd usługi lub przekroczenie 30 minut oczekiwania kończy zadanie kodem błędu.

Skrypty wdrożeniowe, dane i pamięć MSAL znajdują się na komputerze obsługującym bramę. [Instrukcja lokalnego odtworzenia projektu](aktualizacja-walidacja.md) opisuje pracę z Power BI Desktop.

## Test odświeżania przez API

Zadanie uruchomiono testowo z Harmonogramu zadań Windows 30 grudnia 2026 r. o 23:54. Poniższe godziny podano w czasie polskim. Wynik zweryfikowano w dzienniku zadania, historii Power BI i publicznym raporcie.

| Kontrola | Wynik |
|---|---|
| GPW i KNF | 0 nowych raportów. Katalog zgodny z zatwierdzonym eksportem |
| Dane finansowe | 359 spółek, 54 769 unikalnych kontekstów |
| Kontrole kwartalne | 49 783 sprawdzenia, 0 rozbieżności |
| Pokrycie historyczne | 64 z 64 miar finansowych |
| Uwierzytelnianie | 31 grudnia, 00:09:39. Bez interakcji użytkownika |
| Historia Power BI | `ViaApi`, `Completed`, od 00:09:44 do 00:11:42 |
| Harmonogram Windows | Kod zakończenia `0` |
| Publiczny kalendarz | 43 249 wpisów i 359 spółek, zgodnie z eksportem. Najnowszy wpis Bio Planet z 29 grudnia |

Test potwierdził automatyczne odświeżenie przy braku nowych publikacji. Wcześniejsza próba API przekroczyła limit czasu połączenia z bramą. Po restarcie bramy potwierdzono odświeżenie ręczne, a po skonfigurowaniu pamięci MSAL wykonano opisany test automatyczny.

[Microsoft – uruchamianie odświeżenia](https://learn.microsoft.com/en-us/rest/api/power-bi/datasets/refresh-dataset) · [Historia odświeżeń](https://learn.microsoft.com/en-us/rest/api/power-bi/datasets/get-refresh-history)
