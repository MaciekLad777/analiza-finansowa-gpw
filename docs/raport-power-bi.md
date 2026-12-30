# Analiza finansowa GPW — warstwa raportowa

Raport monitoruje kondycję finansową emitentów z głównego rynku GPW i łączy porównania sektorowe, sprawozdania finansowe oraz kalendarz publikacji. Strony obejmują przegląd zarządczy, profil emitenta, wyniki operacyjne, przepływy pieniężne, płynność, finansowanie, benchmark branżowy, kalendarz publikacji oraz jakość danych.

## Konstrukcja modelu

Warstwa raportowa pozostawia dostępne 64 miary finansowe i 5 miar kalendarza i dodaje miary kontekstowe. Odłączone wymiary okresu i waluty kontrolują wartości punktowe przez `TREATAS`. Trendy korzystają z odrębnego kontekstu osi oraz maksymalnie pięciu lat historii, bez przekraczania analizowanego okresu. Dla perspektywy rocznej porównywane są daty kończące rok w tym samym miesiącu i dniu co wybrany okres. Macierz sprawozdań wykorzystuje rzeczywiste daty końca okresów z eksportu finansowego, dzięki czemu nie wykonuje obliczeń dla wszystkich dni kalendarzowych.

Kwoty są prezentowane w milionach wybranej waluty. Mediany i wskaźniki bezwymiarowe korzystają z własnej kwalifikacji danych. Domyślna perspektywa roczna odpowiada ostatniemu dostępnemu zamkniętemu rokowi kalendarzowemu. W przypadku braku kontekstu pojedynczego emitenta profil prezentuje KGHM; przy wyborze wielu emitentów wymagany jest wybór konkretnej spółki. Zakres dat publikacji jest niezależny od okresu sprawozdawczego.

## Dobór wizualizacji i kontrola porównywalności

- Karty finansowe prezentują wartości, a pod nimi liczebność próby i zmianę r/r, jeśli poprzednia wartość pozwala na jej interpretację. Dla pozycji już wyrażających dynamikę podawana jest liczebność. Dla wskaźników procentowych zmiana jest wyrażana w punktach procentowych, a dla kwot w procentach przy dodatniej bazie. Brak danych pozostaje pustą wartością.
- Most EBIT wykorzystuje próbę emitentów z kompletem obu wartości przychodów i wyników operacyjnych oraz dodatnimi przychodami w obu okresach. Początkowa wartość EBIT wraz z dwoma składnikami zmiany daje wartość EBIT bieżącego tej samej próby.
- Bilans dzieli aktywa i źródła finansowania na dwa osobne słupki procentowe. Do profilu wykorzystywane są wartości jednego emitenta.
- Macierz sprawozdań zestawia wartość pozycji, dynamikę r/r i udział w bazie. Dla rachunku wyników i przepływów bazę stanowią przychody, dla bilansu aktywa. Dynamika wymaga dostępnej wartości bieżącej oraz dodatniej wartości bazowej.
- Wykres benchmarku ma jawny zakres wzrostu od −100% do +200% oraz marży od −100% do +100%, aby obserwacje o skrajnych mianownikach nie przesłaniały pozostałych spółek. Pełne wartości pozostają w tabeli porównawczej.
- Strona jakości prezentuje migawkę pokrycia miar po przekształceniu kolumn okresowych do postaci długiej, grupy metod rekonstrukcji oraz identyfikatory źródłowych raportów. Migawka pokrycia dotyczy całej populacji eksportu; miary finansowe reagują na filtry bieżącego raportu.

## Kalendarz publikacji

Kalendarz obejmuje **43 245 wpisów o raportach okresowych 359 spółek** z GPW i KNF. Ten sam raport może wystąpić w obu źródłach. Filtry obejmują emitenta, branżę i datę publikacji. Wykresy pokazują liczbę wpisów według roku i medianę czasu publikacji według branży.

Dla 40 358 wpisów z poprawną datą końca okresu mediana wyniosła **58 dni**, a **59,7%** publikacji nastąpiło w ciągu 60 dni. Liczymy dni kalendarzowe od końca okresu do publikacji. Brak daty końca okresu lub ujemny odstęp wyklucza wpis z obliczeń czasu. Próg 60 dni służy do porównań.



## Aktualizacja oraz ponowne generowanie

`run-update.ps1` uzupełnia dane i wykonuje eksport. Odświeżenie w Power BI Desktop importuje pliki do modelu, przelicza wymiary i miary kontekstowe oraz aktualizuje wizualizacje. Parametr `Folder danych` umożliwia przeniesienie katalogu eksportu. Pliki źródłowe raportu w formacie PBIR i TMDL pozwalają prześledzić wiązania każdej wizualizacji z miarami oraz reguły formatowania.

## Weryfikacja

[**Otwórz interaktywny raport w Power BI — bez logowania**](https://app.powerbi.com/view?r=eyJrIjoiN2JjYzQzNTktMWQ3NC00ZmNlLTg1NDAtNjM3ZjI0ZDJlMTU2IiwidCI6IjU1MjViMTZiLTI0NTUtNDVhMy04YzhiLTVmYTE4NDcwMGJjYiJ9)

Po ponownym otwarciu projektu bez odświeżania potwierdzono 54 769 kontekstów finansowych i 43 245 wpisów. Porównanie liczby wpisów, liczby prawidłowych terminów, mediany i odsetka do 60 dni dla 359 spółek wykazało 0 rozbieżności. [Historia audytów](koncowa-walidacja/README.md).
