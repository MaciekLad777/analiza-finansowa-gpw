# Odtworzenie danych i aktualizacja raportu

Poniższa instrukcja dotyczy lokalnej pracy z Power BI Desktop. Codzienny cykl publicznego raportu w Power BI Service oraz wynik testu API opisuje [odświeżanie GPW Publiczny](odswiezanie-power-bi-service.md).

## Wymagania

- Python 3.11, dostęp do internetu i miejsce na lokalną bazę danych.
- Windows i Power BI Desktop do pracy z plikiem PBIP.
- Do automatycznego odświeżania XMLA: Power BI Desktop Bridge CLI (`powerbi-desktop`), biblioteki TOM i program `dscmd` DAX Studio oraz środowisko .NET wymagane przez jego wersję.

## Pierwsze uruchomienie

Z katalogu głównego projektu wykonaj:

```powershell
.\scripts\setup.ps1
.\scripts\run-backfill.ps1
.\scripts\configure-powerbi.ps1
```

`setup.ps1` tworzy środowisko Python i inicjuje katalog źródłowy. `run-backfill.ps1` wznawialnie uzupełnia archiwum publikacji, wykonuje walidację oraz generuje CSV w `data/export`. Pełne pobranie może trwać wiele godzin i wymaga kilku gigabajtów przestrzeni. Dzienniki przebiegu są zapisywane w `logs/`.

`configure-powerbi.ps1` ustawia parametr `Folder danych` na bezwzględną ścieżkę do lokalnego eksportu. Można wskazać inny katalog parametrem `-DataFolder`. Wykonaj tę operację przy zamkniętym docelowym PBIP. Następnie otwórz [projekt](../Power%20BI/Analiza%20finansowa%20GPW.pbip), użyj polecenia **Odśwież** w Desktop i zapisz raport. Zmiana ścieżki jest lokalnym ustawieniem środowiska.

## Regularna aktualizacja

```powershell
# Pobranie i zweryfikowany eksport, bez otwartego Power BI Desktop
.\scripts\run-update.ps1 -DataOnly

# Pełny cykl z otwartym docelowym PBIP
.\scripts\run-update.ps1 -AnalysisServicesBin 'C:\ścieżka\do\bibliotek\bin'

# Powtórzenie importu po zatwierdzonym eksporcie
.\scripts\run-update.ps1 -RefreshOnly -AnalysisServicesBin 'C:\ścieżka\do\bibliotek\bin'
```

`AnalysisServicesBin` wskazuje katalog zawierający `Microsoft.AnalysisServices.Core.dll` oraz `Microsoft.AnalysisServices.Tabular.dll`. Skrypt zakłada, że `dscmd.exe` znajduje się w katalogu nadrzędnym; w pozostałych konfiguracjach można wskazać `-DaxStudioCli`. Ścieżki można również skonfigurować zmiennymi środowiskowymi `POWERBI_ANALYSIS_SERVICES_BIN` i `POWERBI_DAXSTUDIO_CLI`. Jeśli instalacja `dscmd` wymaga własnego środowiska .NET, ustaw `DOTNET_ROOT` zgodnie z jej konfiguracją.

Domyślna porcja to 500 raportów GPW i proporcjonalna porcja OAM. Parametry `-Workers` oraz `-Limit` pozwalają dostosować ilość pracy. Opcja `-Scratch` tworzy tymczasową migawkę bazy na dysku systemowym i przyspiesza obliczenia, jeśli główne archiwum znajduje się na wolniejszym nośniku.

Skrypt stosuje blokadę plikową, wykonuje aktualizację, przygotowuje eksport w katalogu roboczym i przez kontrolę rachunkową dopuszcza go do importu. W przypadku otwartego modelu identyfikuje właściwy lokalny proces na podstawie ścieżki PBIP, łączy się z jego silnikiem XMLA, wykonuje pełne odświeżenie oraz uzgadnia liczebności tabel i wyniki DAX z referencją Python. Operacja zapisu w Power BI Desktop utrwala pamięć podręczną.

Dzienniki i wyniki kolejnych lokalnych testów mogą być zapisywane w katalogu `logs/validation` lub innej lokalizacji przekazanej parametrem `-EvidencePath`.

## Odtworzenie kontroli

```powershell
$env:PYTHONPATH = 'src'
.venv\Scripts\python.exe -m unittest discover -s tests -v
.venv\Scripts\python.exe src/pipeline.py status
.venv\Scripts\python.exe src/validate_source_sample.py
.venv\Scripts\python.exe src/audit_scale.py --output data/audyt-skali.json --changes data/audyt-zmian.json
```

[Zapytanie finansowe](test_miar_finansowych.dax) jest aktualizowane po eksporcie. Skrypt `compare_dax_results.py` porównuje wynik zaimportowanego modelu z oczekiwanymi wartościami, uwzględniając dane liczbowe i braki. Kod `validate_model_counts.py` uzgadnia liczebność tabel z plikami CSV. Kontrole źródłowe wykorzystują próbę z `seed/source-validation.json`.

## Zarejestrowane wyniki

Końcowy przepływ z 23 grudnia 2026 r. obejmował rzeczywiste pobrania, przeliczenie, kontrolę integralności SQLite, automatyczny import XMLA oraz zapis i ponowne otwarcie PBIP. W [raporcie końcowym](koncowa-walidacja/README.md) znajdują się wyniki, rejestr napraw i protokoły odzysku. W [przebiegu testu przyrostowego](test-aktualizacji/po-pobraniu.json) zapisano liczebności katalogu i dane kontrolne przed końcowymi naprawami.

Przykład konfiguracji harmonogramu aktualizacji dla prywatnego repozytorium jest w [automation/update-private.yml.example](../automation/update-private.yml.example). Publiczny workflow sprawdza kod i testy bez pobierania danych giełdowych.

Eksport publicznego modelu przygotowuje `src/publications.py`. Do tabeli Publikacje trafiają wyłącznie identyfikatory, typ raportu, daty i odstęp w dniach. Szczegóły opisuje [warstwa raportowa](raport-power-bi.md).
