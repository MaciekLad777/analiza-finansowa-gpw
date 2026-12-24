# Analiza finansowa GPW — warstwa raportowa

Raport monitoruje kondycję finansową emitentów z głównego rynku GPW i łączy porównania sektorowe, sprawozdania finansowe oraz dane rynkowe. Strony obejmują przegląd zarządczy, profil emitenta, wyniki operacyjne, przepływy pieniężne, płynność, finansowanie, benchmark branżowy, perspektywę rynkową oraz jakość danych.

## Konstrukcja modelu

Warstwa raportowa pozostawia dostępne 71 miar podstawowych i dodaje miary kontekstowe. Odłączone wymiary okresu i waluty kontrolują wartości punktowe przez `TREATAS`. Trendy korzystają z odrębnego kontekstu osi oraz maksymalnie pięciu lat historii, bez przekraczania analizowanego okresu. Dla perspektywy rocznej porównywane są daty kończące rok w tym samym miesiącu i dniu co wybrany okres. Macierz sprawozdań wykorzystuje rzeczywiste daty końca okresów z eksportu finansowego, dzięki czemu nie wykonuje obliczeń dla wszystkich dni kalendarzowych.

Kwoty są prezentowane w milionach wybranej waluty. Mediany i wskaźniki bezwymiarowe korzystają z własnej kwalifikacji danych. Domyślna perspektywa roczna odpowiada ostatniemu dostępnemu zamkniętemu rokowi kalendarzowemu. W przypadku braku kontekstu pojedynczego emitenta profil prezentuje KGHM; przy wyborze wielu emitentów wymagany jest wybór konkretnej spółki. Zakres dat notowań i publikacji jest niezależny od okresu sprawozdawczego.

## Dobór wizualizacji i kontrola porównywalności

- Karty finansowe prezentują wartości, a pod nimi liczebność próby i zmianę r/r, jeśli poprzednia wartość pozwala na jej interpretację. Dla pozycji już wyrażających dynamikę podawana jest liczebność. Dla wskaźników procentowych zmiana jest wyrażana w punktach procentowych, a dla kwot w procentach przy dodatniej bazie. Brak danych pozostaje pustą wartością.
- Most EBIT wykorzystuje próbę emitentów z kompletem obu wartości przychodów i wyników operacyjnych oraz dodatnimi przychodami w obu okresach. Początkowa wartość EBIT wraz z dwoma składnikami zmiany daje wartość EBIT bieżącego tej samej próby.
- Bilans dzieli aktywa i źródła finansowania na dwa osobne słupki procentowe. Do profilu wykorzystywane są wartości jednego emitenta.
- Macierz sprawozdań zestawia wartość pozycji, dynamikę r/r i udział w bazie. Dla rachunku wyników i przepływów bazę stanowią przychody, dla bilansu aktywa. Dynamika wymaga dostępnej wartości bieżącej oraz dodatniej wartości bazowej.
- Wykres benchmarku ma jawny zakres wzrostu od −100% do +200% oraz marży od −100% do +100%, aby obserwacje o skrajnych mianownikach nie przesłaniały pozostałych spółek. Pełne wartości pozostają w tabeli porównawczej.
- Strona jakości prezentuje migawkę pokrycia miar po przekształceniu kolumn okresowych do postaci długiej, grupy metod rekonstrukcji oraz identyfikatory źródłowych raportów. Migawka pokrycia dotyczy całej populacji eksportu; miary finansowe reagują na filtry bieżącego raportu.
- Mnożniki rynkowe wyliczane są z udokumentowanych publikacji rocznych. Zmiana kursu odnosi się do ceny i wybranego okna sesji.

## Aktualizacja oraz ponowne generowanie

`run-update.ps1` uzupełnia dane i wykonuje eksport. Odświeżenie w Power BI Desktop importuje pliki do modelu, przelicza wymiary i miary kontekstowe oraz aktualizuje wizualizacje. Parametr `Folder danych` umożliwia przeniesienie katalogu eksportu. Skrypt `build_report.py` odtwarza definicję raportu i rozszerzeń modelu. Pliki źródłowe raportu w formacie PBIR i TMDL pozwalają prześledzić wiązania każdej wizualizacji z miarami oraz reguły formatowania.

## Weryfikacja

Testy lokalnego silnika DAX obejmują porównanie 64 miar raportowych z miarami podstawowymi przy jawnie nałożonych filtrach. Cztery badane konteksty to rok 2025, KGHM w III kwartale 2026, branża górnictwa metali w roku 2025 oraz narastająco do III kwartału 2026. Wynik pierwszego porównania to 256 zgodnych obliczeń, w tym 55 zgodnych pustych wartości. Szczegóły zapytań i wyników znajdują się w [`walidacja-raportu-dax.json`](walidacja-raportu-dax.json). Osobne zapytania sprawdzają kontekst daty, trend historyczny, filtr emitenta oraz notowania i reakcję na publikacje.

W walidacji wizualnej sprawdzono renderowanie dziewięciu stron w Desktop. Pierwsza iteracja ujawniła obcięcie etykiet KPI, nieporównywalne kalendarzowe daty końca roku na osi i problem składniowy macierzy profilu. Definicje zostały poprawione, a wykres rozrzutu uzyskał opisany zakres. Przy końcowym odświeżeniu potwierdzono ponownie 256 zgodnych obliczeń bez rozbieżności, wykonanie wszystkich 39 miar opisowych KPI, obliczenie macierzy profilu oraz zgodność dekompozycji EBIT. Wyniki końcowych zapytań DAX zawiera [plik walidacyjny](walidacja-koncowa-raportu.json).

W Desktop sprawdzono zmianę perspektywy z rocznej na kwartalną, synchronizację w widoku wyników operacyjnych, wybór branży, daty końca okresu, waluty i pojedynczego emitenta oraz powrót do stanu domyślnego po aktywacji przycisku „Wyczyść filtry”. Drillthrough po ISIN przeniósł kontekst AC S.A. i III kwartału 2026 do profilu. Nawigator górny otworzył stronę rynkową, której zakres dat pozostał niezależny. Zakres rynkowy 2025–2026 oraz filtr waluty EUR potwierdzono również bezpośrednimi zapytaniami DAX.

Walidator struktury PBIR zgłosił zero błędów i ostrzeżeń. Fab Inspector zgłosił zero błędów i 18 zaleceń projektowych dotyczących liczby pól w tabelach, widoczności strony profilu z funkcją drillthrough, określonych kolorów i wysokości płótna przekraczającej domyślną regułę 720 px. Raport ma zgodnie ze specyfikacją widoczny profil, szczegółowe tabele i płótno 1920 × 1080 z dopasowaniem do strony.

## Kontrola przed prezentacją

Wersja prezentacyjna porządkuje etykiety osi i format jednostek wykresów, sortuje publikacje od najnowszych, wyrównuje szerokości tabel i skraca nagłówki macierzy benchmarku. Ranking marży EBIT prezentuje zakres od −100% do +100%, aby skrajne wartości wskaźników nie uniemożliwiały odczytania pozostałych obserwacji. Pełne wyniki pozostają w tabeli. Wartości r/r na kartach agregatów zależą również od pokrycia danych w obu okresach. Liczebność próby przy karcie ułatwia interpretację.

Przegląd ujawnił trzy błędy jednostek źródłowych. Wprowadzono wyjątki na poziomie identyfikatora konkretnego sprawozdania w `financial.py`, zachowując możliwość ponownego przeliczenia danych przy kolejnych eksportach. Korekty obejmują wartości pieniężne, bez zmieniania miar na akcję i innych jednostek niepieniężnych.

| Emitent, okres, raport | Wartość przychodów przed korektą | Wartość potwierdzona | Podstawa |
|---|---:|---:|---|
| 11 bit studios, 2025 FY, `OAM:FEA0935B32E455D6C1258DE00028A5E3` | 141 034 322 000 PLN | 141 034 322 PLN | [Audytowane sprawozdanie](https://ir.11bitstudios.com/wp-content/uploads/2026/04/Sprawozdanie-finansowe-11-bit-studios-S.A.-za-2025-rok.pdf#page=5) |
| FERRO, 2024 FY, `OAM:88493144FF823B5BC1258C5E005647DE` | 783 369 PLN | 783 369 000 PLN | [Sprawozdanie rady nadzorczej](https://www.bankier.pl/static/att/emitent/2025-05/Informacja-i-sprawozdanie-Rady-Nadzorczej-za-2024_202505271272492683.pdf#page=5) |
| NPL Nova, 2024 FY, `OAM:08698EEC610A440FC1258C5B005EBE96` | 4 284 401 960 PLN | 4 284 401,96 PLN | [Sprawozdanie porównawcze 2025](https://cdn.financialreports.eu/financialreports/media/filings/5734/2025/RNS/5734_rns_2025-09-26_c7d9731e-1ed1-4d96-a600-db6a38238607.pdf#page=12) |

Mechanizm nadpisania ogranicza się do zweryfikowanych identyfikatorów oraz jednostek. Dla FERRO i NPL Nova skorygowano skalę faktów XBRL denominowanych w PLN. Dla 11 bit studios poprawiono mnożnik formularza. Wyniki testów wcześniejszej migawki nie stanowią potwierdzenia poprawności nowych danych po korekcie i ponownym eksporcie.

Po ponownym eksporcie model zawiera 359 emitentów, 53 434 okresy sprawozdawcze, 1 613 428 notowań i 23 407 zdarzeń publikacyjnych. Kontrola rekonstrukcji sprawdziła 45 707 równości kwartalnych bez rozbieżności. W lokalnym modelu DAX ponownie wykonano 256 porównań z miarami podstawowymi bez rozbieżności. Sprawdzono także konkretne skorygowane wartości przychodów oraz komunikaty wymagające wyboru branży lub emitenta. Wyniki są zapisane w [walidacji prezentacyjnej](walidacja-prezentacyjna.json).

Po pierwszym przeglądzie przeprowadzono odrębny audyt skali na całym zbiorze. Skorygowano wartości za 2023 r. FERRO i NPL Nova oraz inne potwierdzone niezgodności. Metodykę, źródła i rejestr korekt zawiera [audyt skali danych](audyt-skali.md).

Końcowy przegląd wizualny wykonano w Power BI Desktop na wszystkich dziewięciu stronach po odświeżeniu modelu. Po ponownej korekcie kolejności branż i jednostki cyklu gotówkowego wyrenderowano jeszcze raz przegląd zarządczy oraz stronę płynności bezpośrednio z docelowego PBIP. Potwierdzono poprawne renderowanie kart, wykresów, macierzy, tabel, odnośników, nagłówków i filtrów. Macierz wieloletnia profilu pozwala na poziome przewijanie. Wersja docelowa została otwarta z zapisaną migawką 53 434 okresów analitycznych i potwierdzona odczytem DAX.

## Końcowa aktualizacja i weryfikacja

21 grudnia 2026 r. wykonano pełny przebieg aktualizacji lokalnej na rzeczywistych danych, świeży eksport i odświeżenie docelowego modelu. Po zapisaniu PBIP otwarto projekt ponownie i potwierdzono 53 431 rekordów finansowych oraz poprawne dane FERRO i NPL Nova. Ponowny test obejmował 72 977 porównań DAX z Pythonem bez rozbieżności oraz niezależną próbę 24 pozycji siedmiu emitentów. Szczegóły i dowody są dostępne w [dokumentacji końcowej walidacji](aktualizacja-walidacja.md).

W finalnej migawce z 23 grudnia 2026 r. wszystkie dziewięć stron zostało ponownie ocenionych po odzyskaniu danych z uszkodzonych pakietów KNF. Liczba zaleceń projektowych Fab Inspector zmniejszyła się z 18 do dziewięciu po powiązaniu ustawień kolorów z motywem. Zachowano 197 wizualizacji, wszystkie wiązania zapytań i filtry. Końcowy model ma 54 769 kontekstów finansowych i przeszedł 73 105 porównań DAX oraz 66 dodatkowych kontroli historycznych. [Raport z końcowego audytu](koncowa-walidacja/README.md).
