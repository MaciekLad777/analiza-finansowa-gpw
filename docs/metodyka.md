# Metodyka przygotowania danych finansowych

## Cel i populacja

Analiza kondycji finansowej 359 emitentów z głównego rynku GPW z kodem ISIN rozpoczynającym się od PL, według listy z 18 grudnia 2026 r. To panel spółek należących do analizowanego uniwersum obecnie. Historyczne zestawienia nie są reprezentatywną rekonstrukcją wszystkich emitentów notowanych w danym dniu (błąd przeżywalności). Klasyfikację branżową pozyskano z listy instrumentów GPW z tego samego dnia, zapisano w `seed/sectors.json` i przypisano po ISIN. Historyczne zmiany klasyfikacji wymagają odrębnej tabeli.

## Przebieg analizy

| Etap | Technika | Uzasadnienie i dowód |
|---|---|---|
| 1. Inwentaryzacja | Katalog raportów według ISIN, typu, daty publikacji i źródła | Pozwala odróżnić brak publikacji, brak odczytu i oczekujące pobranie. Statusy oraz adresy są w tabeli `filings`. |
| 2. Ekstrakcja | Parsowanie HTML, komórek XML, faktów iXBRL oraz wierszy PDF | Zapis oryginalnej etykiety, wartości, jednostki, kontekstu i identyfikatora dokumentu. Pliki źródłowe są odczytywane w pamięci. |
| 3. Harmonizacja | Słownik pojęć, jednostki bazowe i rozpoznawanie zakresu sprawozdania | Porównanie danych wymaga zgodności waluty, skali, zakresu konsolidacji i okresu. |
| 4. Rekonstrukcja okresu | Granice półrocza i roku na podstawie dwóch niezależnych, jawnie datowanych okresów narastających tego samego roku obrotowego | Wymagamy pierwszego dnia miesiąca, zgodnej długości miesięcznej i jednoznacznego kalendarza; obsługuje także przesunięty rok obrotowy. |
| 5. Odzysk porównań | Odczyt kolumny porównawczej przy jawnej parze zakresów dat | Odtwarza rzeczywiste wartości z poprzednich sprawozdań. Brak jednoznacznych dat oznacza brak zaakceptowanego odczytu. |
| 6. Rekonstrukcja kwartału | Różnica dwóch wartości narastających o identycznym początku okresu | Metoda odpowiada rachunkowej addytywności przepływów w czasie. Oba raporty są wskazane w śladzie obliczenia. |
| 7. Rekonstrukcja TTM | Cztery kolejne kwartały lub FY poprzedni + YTD bieżący − YTD poprzedni | Pozwala odzyskać 12 miesięcy także przy braku jednego odczytu kwartalnego. Obie metody są porównywane, gdy występują równocześnie. |
| 8. Walidacja PDF | Dopasowanie układu kolumn, dat, zakresu i skali przy minimum dwóch pozycjach kotwiczących | Pozycje bilansowe muszą zgadzać się z niezależnym odczytem tego samego formularza; metoda zapisana wraz z numerem strony i skalą. |
| 9. Walidacja spójności | Równanie bilansu, konflikty źródeł, wersje publikacji, brak duplikatów | Umożliwia odtworzenie i przegląd każdej odrzuconej lub zaakceptowanej obserwacji. |
| 10. Model semantyczny | Schemat z wymiarami spółki i czasu, miary DAX, wspólne filtry | Wskaźniki są liczone po załadowaniu nowych danych i reagują na kontekst wybranej spółki, branży i okresu. |

### Przykład rekonstrukcji

Jeżeli raporty wskazują okresy 01.01–31.03 i 01.01–30.09 tego samego roku, a formularz półroczny ma jawne oznaczenie roku i kwartału 2, można wyznaczyć 01.01–30.06. Dla tej samej definicji przychodów, zakresu i waluty:

- I kwartał = YTD 3M
- II kwartał = YTD 6M − YTD 3M
- III kwartał = YTD 9M − YTD 6M
- IV kwartał = FY − YTD 9M

Ilustracja metody, wartości umowne: YTD 3M = 100 mln PLN, YTD 6M = 235 mln PLN, YTD 9M = 340 mln PLN. Wynik III kwartału wynosi 105 mln PLN. Pozycje bilansowe reprezentują stan na koniec okresu, więc odejmowanie stanów nie służy obliczaniu wartości kwartalnej.

### Reguły ostrożności

- Brak wartości ma znaczenie semantyczne NULL/BLANK. Zero jest prawidłową wartością tylko wtedy, gdy pochodzi z raportu lub obliczenia.
- Nie stosujemy interpolacji, wypełniania średnią, prognozowania ani przypisywania zer do brakujących sprawozdań. Uzupełnienia są oparte na danych opublikowanych i tożsamościach rachunkowych.
- Wybór źródła preferuje jednoznaczny standardowy fakt XBRL, następnie bieżącą kolumnę formularza, kolumnę porównawczą i zweryfikowany PDF. Sprzeczne wartości w tej samej klasie i dacie pozostają niezaakceptowane. Dane są widokiem według aktualnie dostępnych wersji i mogą zawierać przekształcenia porównawcze publikowane po analizowanym okresie.
- Relacja CHF, EUR, USD itd. pozostaje w oryginalnej walucie. Sumy w Power BI wymagają pojedynczej waluty. Mediany wskaźników bezwymiarowych mogą porównywać spółki w różnych walutach.
- Wskaźniki proporcji są obliczane dla każdej spółki i dopiero następnie agregowane medianą. Zmiany EBIT są liczone na wspólnej próbie. Brak porównania, nieodpowiedni mianownik lub niespójny zakres powoduje BLANK.
- Przy rentowności kapitału średni stan to średnia wartości na otwarcie i zamknięcie analizowanego okresu, a wynik jest przypisany do wybranego okresu (bez automatycznej annualizacji). Ujemny kapitał własny wyklucza ROE.
- DPO używa kosztu własnego sprzedaży jako przybliżenia zakupów, wyłącznie przy dostępności odpowiednio szczegółowych sald handlowych. CCC korzysta ze wspólnej próby.
- Dług finansowy obejmuje rozpoznane pożyczki i kredyty w obu terminach zapadalności. Pełne zadłużenie wraz z leasingiem wymaga spójnych zasad przypisania zobowiązań leasingowych. Szeroka etykieta „dług netto” nie może zastępować długu brutto.
- FCF wymaga udokumentowanej gotówkowej pozycji nakładów inwestycyjnych. CFI jest osobną wielkością. EBITDA jest dostępna, gdy raport zawiera jednoznaczną pozycję; różne definicje EBITDA emitentów pozostają źródłem nieporównywalności.
- Dla spółek finansowych stosowana jest oddzielna grupa działalności, a wybrane miary przedsiębiorstw niefinansowych ukrywają jej rekordy. Szczegółowe wskaźniki regulacyjne banków i ubezpieczycieli wymagają dalszej mapy danych.


## Struktura danych i ścieżka audytu

`data/export/analiza_finansowa.csv` zawiera jedną obserwację dla spółki, perspektywy i końca okresu. Klucz `period_id` wiąże analityczny rekord z tabelą `pochodzenie_danych.csv`. Pole `filings` zawiera identyfikatory źródłowych publikacji lub, w przypadku TTM, klucze okresów użytych do obliczenia. Identifikatory publikacji można odszukać w `raporty.csv`, aby dotrzeć do adresu źródła. `pokrycie_analizy.csv` oraz `audyt_analityki.json` dokumentują pokrycie i zastosowane techniki. `kontrola_bilansu.csv` i `rozbieznosci_zrodel.csv` stanowią osobne raporty QA.

## Źródła i literatura

- [GPW — lista spółek](https://www.gpw.pl/spolki)
- [GPW — ESPI](https://www.gpw.pl/komunikaty)
- [KNF — oficjalny mechanizm przechowywania informacji OAM](https://moam.knf.gov.pl/moam.nsf)
- [IFRS — MSR 34 Śródroczna sprawozdawczość finansowa](https://www.ifrs.org/issued-standards/list-of-standards/ias-34-interim-financial-reporting/)
- [IFRS — MSR 7 Rachunek przepływów pieniężnych](https://www.ifrs.org/issued-standards/list-of-standards/ias-7-statement-of-cash-flows/)
## Dodatkowe techniki rekonstrukcji

Rozpoznanie brakującego numeru kwartału wymaga jawnego nagłówka narastającego oraz zgodności granic dat z okresem miesięcznym. Formularze oznaczone Q/QR, P/SA-P albo R/SA-R pozwalają odtworzyć zakres jednostkowy, kiedy pierwotna ekstrakcja go pominęła. W formularzach zawierających dwa bloki sprawozdawcze rozdzielenie zakresu wymaga jawnej kolejności nagłówków skonsolidowanego i jednostkowego oraz powtarzalnej struktury przychodów, EBIT i aktywów. Jest to reguła deterministyczna.

Ścisłe etykiety kosztów sprzedaży, amortyzacji, sald handlowych i zobowiązań finansowych można przypisać do kodów analitycznych bez rozszerzania ich znaczenia. EBITDA może być odtworzona z EBIT i amortyzacji, jeśli obie wartości pochodzą z tego samego raportu, okresu, zakresu i waluty. Jeśli występuje raportowana EBITDA, ma pierwszeństwo. W rachunku przepływów pieniężnych PDF dopuszczamy odczyt łącznych wydatków na nabycie aktywów trwałych i wartości niematerialnych po potwierdzeniu dwóch podsumowań CFO/CFI/CFF oraz zgodności zakresów dat.



Ślad `slad_obliczen.csv` zachowuje również składniki pośrednie potrzebne do odtworzenia TTM i wartości kwartalnych. `validate_analytics.py` sprawdza unikalność kluczy, klucze obce oraz równania kwartalne. Aktualny, automatycznie generowany raport jakości znajduje się w [raport-jakosci.md](raport-jakosci.md).
## Kontrola bilansu przed wskaźnikami

Bilans podlega ponownej walidacji na ujednoliconych wartościach wybranego źródła, zawsze dla jednej spółki, zakresu konsolidacji, waluty i daty. Wyznaczamy residual aktywa − kapitał własny − zobowiązania oraz, jeśli dostępne, rozbieżność zobowiązań ogółem z sumą zobowiązań krótko- i długoterminowych. Tolerancja odpowiada większej z wartości 1 000 jednostek waluty bazowej oraz 0,1% aktywów. Jeżeli któraś z możliwych kontroli nie przejdzie, stany bilansowe tego rekordu pozostają w źródłowej bazie i w pliku `bilans_kontrola_analityczna.csv`, a warstwa wskaźnikowa pomija ten zestaw stanów. Nie rozstrzygamy arbitralnie, która z rozbieżnych pozycji jest prawidłowa. Wiersze bez kompletu danych do równania bilansowego mają status `insufficient`. Jest to odrębne od zweryfikowanej zgodności.

W modelu semantycznym liczniki zdarzeń mają wartość 0 dla niepustej próby bez zdarzenia. W DAX COUNTROWS dla pustej tabeli zwraca BLANK, dlatego wykorzystujemy COALESCE w liczniku i zachowujemy BLANK przy braku mianownika. Zasada zgodna z [dokumentacją COUNTROWS](https://learn.microsoft.com/dax/countrows-function-dax).

## Kalendarz publikacji

Kalendarz obejmuje **43 245 wpisów o raportach okresowych 359 spółek** z GPW i KNF. Ten sam raport może wystąpić w obu źródłach. Filtry obejmują emitenta, branżę i datę publikacji. Wykresy pokazują liczbę wpisów według roku i medianę czasu publikacji według branży.

Dla 40 358 wpisów z poprawną datą końca okresu mediana wyniosła **58 dni**, a **59,7%** publikacji nastąpiło w ciągu 60 dni. Liczymy dni kalendarzowe od końca okresu do publikacji. Brak daty końca okresu lub ujemny odstęp wyklucza wpis z obliczeń czasu. Próg 60 dni służy do porównań.
