# Analiza finansowa spółek GPW

[**Otwórz interaktywny raport w Power BI — bez logowania**](https://app.powerbi.com/view?r=eyJrIjoiN2JjYzQzNTktMWQ3NC00ZmNlLTg1NDAtNjM3ZjI0ZDJlMTU2IiwidCI6IjU1MjViMTZiLTI0NTUtNDVhMy04YzhiLTVmYTE4NDcwMGJjYiJ9)

**Jak zmieniła się rentowność spółek i czy ich zyski przekładają się na gotówkę?** Zbudowałem raport Power BI, który pozwala przejść od wyników rynku do sprawozdania pojedynczej spółki i porównać ją z branżą.

[**Zrzuty raportu**](docs/podglad/README.md) · [Metodyka](docs/metodyka.md) · [Kod transformacji](src/analytics.py) · [Miary DAX](Power%20BI/Analiza%20finansowa%20GPW.SemanticModel/definition/tables/Finanse.tmdl) · [Automatyczne odświeżanie i test API](docs/odswiezanie-power-bi-service.md) · [Audyty danych](docs/koncowa-walidacja/README.md)

**359 spółek · 64 miary finansowe · 5 miar kalendarza · 9 stron raportu**

Python, SQL, SQLite, Power Query i Power BI

![Przegląd zarządczy w Power BI](docs/podglad/01-przeglad-zarzadczy.png)

## Jak czytać wyniki

W 2025 r. mediana marży operacyjnej wyniosła **4,7%** dla 257 spółek. Dodatnie przepływy operacyjne miało **72%** z 314 spółek. Raport pokazuje liczebność próby pod każdym wskaźnikiem, ponieważ dostępność danych różni się między miarami.

**Przykład kontroli danych.** W raporcie Selvity za I półrocze 2020 r. trzy różne pozycje trafiły do jednej kategorii przychodów. Po rozdzieleniu sprzedaży, pozostałych przychodów operacyjnych i ich sumy model pokazuje **65,149 mln zł przychodów ze sprzedaży**. [Weryfikacja na dwóch formularzach](docs/koncowa-walidacja/selvita-przychody.json)

Migawka obejmuje 54 769 kontekstów finansowych. Wyniki kalendarza sprawdziłem w DAX i Pythonie dla wszystkich 359 spółek. Po korekcie obsługi zerowego udziału wszystkie 1 436 porównań były zgodne.

## Codzienna aktualizacja

O 07:00 zadanie Windows sprawdza publikacje GPW i KNF, weryfikuje eksport i zleca odświeżenie modelu przez API Power BI. W teście z 31 grudnia 2026 r. usługa potwierdziła status `ViaApi / Completed`. Publiczny kalendarz pokazał 43 249 wpisów, zgodnie z eksportem. [Przebieg i wyniki testu](docs/odswiezanie-power-bi-service.md)

## Podgląd raportu

| Profil finansowy emitenta | Benchmark branżowy |
|---|---|
| [![Profil emitenta](docs/podglad/02-profil-emitenta.png)](docs/podglad/02-profil-emitenta.png) | [![Benchmark](docs/podglad/07-benchmark.png)](docs/podglad/07-benchmark.png) |
| Macierz sprawozdań, analiza pozioma i pionowa | Ranking, mediany branżowe i pozycja spółki |

[**Zobacz dziewięć podglądów raportu →**](docs/podglad/README.md) · [Projekt PBIP](Power%20BI/Analiza%20finansowa%20GPW.pbip) · [Słownik miar](Power%20BI/Slownik%20miar.csv)

## Kalendarz publikacji

Kalendarz obejmuje **43 245 wpisów o raportach okresowych 359 spółek** z GPW i KNF. Ten sam raport może wystąpić w obu źródłach. Filtry obejmują emitenta, branżę i datę publikacji. Wykresy pokazują liczbę wpisów według roku i medianę czasu publikacji według branży.

Dla 40 358 wpisów z poprawną datą końca okresu mediana wyniosła **58 dni**, a **59,7%** publikacji nastąpiło w ciągu 60 dni. Liczymy dni kalendarzowe od końca okresu do publikacji. Brak daty końca okresu lub ujemny odstęp wyklucza wpis z obliczeń czasu. Próg 60 dni służy do porównań.

## Od danych źródłowych do raportu

```mermaid
flowchart LR
    A[GPW / KNF OAM] --> B[Ekstrakcja Python]
    B --> C[(SQLite)]
    C --> D[Normalizacja SQL / Python]
    D --> E[Rekonstrukcja Q / YTD / TTM]
    E --> F[Kontrole jakości]
    F --> G[CSV]
    G --> H[Power Query / TMDL]
    H --> I[Power BI / DAX]
```

Źródła obejmują [komunikaty ESPI GPW](https://www.gpw.pl/komunikaty) i [oficjalny mechanizm KNF OAM](https://moam.knf.gov.pl/moam.nsf). Pakiety są odczytywane w pamięci, a wartości i metadane źródłowe trafiają do SQLite.

### Najważniejsze rozwiązania

- **Harmonizacja sprawozdań.** Rozpoznawanie waluty, jednostek, zakresu konsolidacji, daty okresu i formatu danych z formularzy, ESEF/iXBRL oraz PDF.
- **Rekonstrukcja okresów.** Obliczanie kwartałów z porównywalnych wartości YTD, TTM z kompletu czterech kwartałów i kontrola zgodności kluczy okresów.
- **Analiza finansowa.** Marże, dynamika wyników, ROA, ROE i DuPont, FCF, konwersja gotówki, zadłużenie, płynność oraz porównania sektorowe.
- **Kontrola jakości.** Weryfikacja skali, sald bilansowych i nietypowych zmian r/r, z zachowaniem identyfikatorów źródłowych i śladu obliczeń.
- **Aktualizacja przyrostowa.** Idempotentny zapis obserwacji, walidacja przed wymianą eksportu oraz automatyczne odświeżenie lokalnego modelu XMLA.

## Wyniki walidacji

| Kontrola | Wynik |
|---|---:|
| Zgodność podstawowych miar DAX z referencją Python | 73 105/73 105 |
| Zgodność rekonstrukcji kwartalnej | 49 783/49 783 |
| Kontrola źródłowa pozycji sprawozdawczych | 24/24 |
| Dodatkowe kontrole historyczne po odzysku raportów | 66/66 |
| Testy regresji | 18/18 |
| Naruszenia integralności SQLite | 0 |
| Błędy definicji PBIP/PBIR | 0 |

W audycie historycznym rozstrzygnięto 78 par z błędami skali i 245 sygnałów nietypowych zmian rok do roku. Po weryfikacji źródłowej 243 sygnały usunięto przez korekty normalizacji, a dwa dotyczyły potwierdzonych zmian raportowanych przez emitenta. Odzysk z uszkodzonych pakietów KNF pozwolił pozyskać 402 komórki formularzy oraz 390 komórek tabel PDF.

[Metodyka i decyzje analityczne](docs/metodyka.md) · [Uzupełnienie archiwum](docs/uzupelnienie-knf/README.md) · [Audyt skali](docs/audyt-skali.md) · [Końcowa walidacja](docs/koncowa-walidacja/README.md)

## Uruchomienie lokalne

Wymagania: Python 3.11, Windows i Power BI Desktop. Repozytorium zawiera kod, metadane katalogów źródłowych i definicję modelu. Pełną bazę oraz eksport odtwarza się lokalnie ze źródeł.

```powershell
.\scripts\setup.ps1
.\scripts\run-backfill.ps1
.\scripts\configure-powerbi.ps1
```

Następnie otwórz plik PBIP w Power BI Desktop, odśwież dane i zapisz projekt. Uzupełnienie pełnego archiwum może trwać wiele godzin. Kolejne przyrostowe aktualizacje są dostępne przez `scripts/run-update.ps1 -DataOnly` albo automatycznie z otwartym Power BI Desktop po skonfigurowaniu narzędzi opisanych w instrukcji.

[Instrukcja odtworzenia i aktualizacji →](docs/aktualizacja-walidacja.md)

## Struktura repozytorium

| Element | Zastosowanie |
|---|---|
| [src](src) · `pipeline.py`, `common.py`, `discovery.py`, `financial.py` | Integracja, ekstrakcja i zapis danych |
| `analytics.py`, `publications.py`, `views.sql` | Transformacje, rekonstrukcja i warstwa analityczna |
| [src](src) · `audit_*.py`, `validate_*.py` oraz [tests](tests) | Audyty, niezależne referencje oraz testy regresji |
| `seed/` | Katalogi startowe, klasyfikacja branżowa i reguły potwierdzone źródłowo |
| `Power BI/` | PBIP, PBIR, TMDL, motyw i słownik miar |
| `docs/` | Metodyka, wyniki walidacji i podglądy raportu |
| `automation/` | Przykład automatyzacji danych dla prywatnego repozytorium |

## Zakres i ograniczenia

Badanie obejmuje stałą kohortę 359 emitentów z głównego rynku GPW, ustaloną 18 grudnia 2026 r. Historyczne porównania zawierają błąd przeżywalności. Dostępność wskaźników zależy od kompletności sprawozdań i zakresu działalności spółki. Brakujące wartości pozostają jawne. Pięć historycznych pakietów KNF jest niedostępnych, a dostępne dokumenty alternatywne zachowują własne identyfikatory źródłowe.

Repozytorium zawiera metadane, wybrane dowody audytowe i podglądy warstwy analitycznej. Szczegóły pozyskiwania i korzystania z danych znajdują się w [informacji o danych i źródłach](docs/dane-i-zrodla.md).

Źródłem definicji publicznego raportu jest projekt PBIP w katalogu `Power BI/`. Skrypty `build_model.py` i `build_report.py` dotyczą wcześniejszego modelu lokalnego.
