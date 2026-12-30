# Audyt skali danych sprawozdawczych

## Wyniki weryfikacji za 2023 r.

Weryfikacja dotyczy skonsolidowanych wyników rocznych w PLN. Wszystkie wartości są przed przeliczeniem na jednostki wyświetlania na wykresach.

| Pozycja | FERRO — przed | FERRO — po | NPL Nova — przed | NPL Nova — po |
|---|---:|---:|---:|---:|
| Przychody | 803 219 | 803 219 000 | 4 189 910 060 | 4 189 910,06 |
| EBIT | 100 126 | 100 126 000 | −783 001 150 | −783 001,15 |
| Zysk netto | 67 381 | 67 381 000 | −1 130 608 850 | −1 130 608,85 |
| Aktywa | 768 897 | 768 897 000 | 73 484 658 960 | 73 484 658,96 |
| Kapitał własny | 455 937 | 455 937 000 | 22 444 826 690 | 22 444 826,69 |

- FERRO — raport roczny za 2023 r. oznacza wartości w tysiącach PLN. Dane w formularzu i [sprawozdaniu rady nadzorczej](https://ferro-group.pl/wp-content/uploads/2024/05/Informacja-i-sprawozdanie-Rady-Nadzorczej-za-2023.pdf#page=6) potwierdzają przychody w wysokości 803 219 tys. PLN. Fakty ESEF miały skalę 0 zamiast 3. [Raport ESEF w rejestrze KNF](https://moam.knf.gov.pl/moam.nsf/0/ED27864D0A6964DCC1258AED005A8380).
- NPL Nova — w ESEF zapisano wartości w pełnych PLN z groszami, choć zastosowano skalę 3. Formularz za 2024 r. podaje dla porównania aktywa 73 485 tys. PLN, kapitał własny 22 445 tys. PLN, zaś w kolumnie EUR odpowiednio 16 901 i 5 162 tys. EUR. Potwierdza to zarówno kierunek korekty, jak i przypisanie waluty PLN pierwszym dwóm kolumnom formularzy z 2023 r. [Raport za 2023 r.](https://moam.knf.gov.pl/moam.nsf/0/DEC37CEBF7624F02C1258AEF005D7A4C), [raport porównawczy za 2024 r.](https://moam.knf.gov.pl/moam.nsf/0/08698EEC610A440FC1258C5B005EBE96).
- Dostępne dane jednostkowych formularzy FERRO i NPL Nova za 2023 r. nie potwierdziły analogicznego błędu skali w przychodach jednostkowych. W formularzu jednostkowym NPL Nova przypisanie waluty zostało skorygowane zgodnie z równoległymi wartościami w dwóch walutach.

### Porównywalność okresów FERRO

W trakcie kontroli dynamiki r/r ujawniono również rozbieżność dat początku roku 2022. Okładka formularza SRR wskazywała 10 stycznia, a kontekst przychodów ESEF wskazuje 1 stycznia. Kwota 914 896 tys. PLN jest zgodna w obu reprezentacjach. Zmiana daty początku okresu na 1 stycznia usuwała konflikt dwóch rocznych kontekstów i pozwala użyć przychodów z 2022 r. w porównaniach z 2023 r. [Raport SRR 2022](https://moam.knf.gov.pl/moam.nsf/0/E8DC099E9C583FB1C12589820057D733).

## Zakres i kryteria

Przesiew objął 359 emitentów, 26 103 identyfikatory raportów z dostępnymi pozycjami i 25 115 kombinacji emitenta, zakresu konsolidacji, roku i kwartału. Porównano 17 pozycji z rachunku wyników, bilansu i rachunku przepływów pieniężnych. Sygnał oznacza zgodność relacji w co najmniej trzech różnych pozycjach na poziomie 10³ lub 10⁶, z tolerancją 2,5%, między dwiema reprezentacjami danych. Uwzględniono bieżące kolumny formularzy oraz porównawcze w danych rocznych, a także roczne fakty ESEF z kontekstem bez wymiarów segmentowych. Waluta i zakres konsolidacji są przechowywane przy każdej reprezentacji, ponieważ błąd klasyfikacji waluty może sam być przyczyną rozbieżności.

Uzupełniająca kontrola dynamiki objęła 6 388 segmentów czasowych danych analitycznych. Sygnał powstaje przy jednoczesnej zmianie r/r co najmniej trzech pozycji o czynnik od 300 do 3 000 albo jego odwrotność. Wyniki to 312 par reprezentacji z 49 emitentów oraz 468 sygnałów dynamiki. Sygnały mogą się powtarzać między perspektywami i latami, a także wynikać z różnych definicji okresu, zmiany podmiotu lub przekształcenia zakresu raportowania. Nie stanowią samodzielnej podstawy korekty.

Kierunek potencjalnej korekty sprawdzano z wykorzystaniem niezależnych sprawozdań za ten sam okres, kolumn porównawczych, treści nagłówków i wartości surowych. Dodatkowo porównywano z medianami logarytmów z sąsiednich okresów narastających, odpowiednio przeliczając przepływy do długości okresu. Przypadki o niejednoznacznym kierunku zostały wyłączone z automatycznej zmiany. Przykładowo raport z błędną kwotą w jednej parze może być prawidłowy, jeżeli błędną skalę ma jego odpowiednik.

## Wprowadzone korekty

- 493 identyfikatory raportów z 56 spółek objęto dodatkowymi regułami przypisanymi do konkretnych źródeł. Wprowadzono 494 reguły skali, jednostki lub formatu oraz dodatkową korektę daty początku okresu FERRO. Kolejne iteracje obejmowały także sprawozdania stosujące ten sam format, nawet gdy pierwotnie obie porównywane reprezentacje zawierały identyczny błąd. Szczegółowa lista zawiera identyfikator, emitenta, okres, bezpośredni adres źródła i typ korekty.
- KGHM i wybrane pozostałe spółki podawały wyniki w mln PLN, mimo nagłówka standardowego formularza w tys. PLN. Ujednolicenie opiera się na porównaniu z ESEF i nagłówkami szczegółowymi.
- W części archiwalnych formularzy stosowano separator tysięcy w postaci kropki lub przecinka. Korekta dotyczy pozycji pieniężnych. W 354 dodatkowych dokumentach potwierdzono powtarzalność grupowania co najmniej sześciu komórek w co najmniej trzech metrykach: w 223 przypadkach ze źródłowo widocznym wielokrotnym grupowaniem, a w 131 przypadkach ze zgodnością formatu ze zweryfikowanymi wcześniej dokumentami tego samego emitenta. Materiał dowodowy znajduje się w `seed/verified_form_grouping.json`. Przy nowych pobraniach co najmniej dwa różne pełne zapisy z wielokrotnym grupowaniem tysięcy potwierdzają format formularza.
- Jednolita reguła dla jawnego formatu iXBRL `num-comma-decimal` odczytuje kropki rozdzielające trzycyfrowe grupy jako separatory tysięcy. Przykład PGE: wartość surowa 95.964 przy skali 6 daje 95 964 mln PLN. Poprzedni parser odczytywał ją jako 95,964 mln PLN. Zmiana obejmuje również inne emitenty używające tego formatu.
- Zmiany zapisano w `financial.py`. Ponowny eksport koryguje już zapisane kwoty na podstawie zachowanych wartości surowych. Wyjątki skali ESEF są ograniczone do konkretnego identyfikatora oraz czystej jednostki PLN. Istniejące wartości ze znakiem są przeliczane z zachowaniem znaku. Przy faktach, których poprzedni parser nie odczytał i dla których nie zachował znaku, konieczne jest ponowne pobranie dokumentu, aby uzupełnić je bez zgadywania. Nowe pobrania odczytują ten format prawidłowo.

## Wynik ponownego przesiewu

Po ostatniej iteracji w kontroli porównań z tego samego okresu liczba par spełniających kryteria spadła z 312 do 0. Wynik dotyczy dostępnych i porównywalnych pozycji, dla których istniały dwie reprezentacje. Kolejne archiwalne odczyty mogą dostarczyć dodatkowych porównań. Niezależna kontrola dynamiki r/r pozostaje kontrolą sygnałową.

## Ślad kontroli i powtarzalność

- [Rejestr korekt przypisanych do raportów](audyt-skali-korekty.csv)
- [Porównania przed korektą](audyt-skali-kandydaci.json)
- [Sygnały zmian rok do roku przed korektą](audyt-skali-zmiany.json)
- [Porównania po ostatniej korekcie](audyt-skali-po-korektach.json)
- [Wyniki kontroli formatów GPW](audyt-skali-formaty-formularzy.json) i [OAM](audyt-skali-formaty-oam.json)
- [Kierunki do weryfikacji na podstawie sąsiednich okresów](audyt-skali-kierunki.json)

Skrypt `audit_scale.py` pozwala powtórzyć przesiew. Wyniki przed korektą pozostają zachowane; do powtórnego sprawdzenia można użyć:

```powershell
.venv/Scripts/python.exe src/audit_scale.py --output docs/audyt-skali-po-korektach.json --changes docs/audyt-skali-zmiany-po-korektach.json
```

Mechanizm normalizacji jest idempotentny i stosowany przy każdym eksporcie. Testy regresji sprawdzają interpretację separatorów, specyficzność wyjątków i zachowanie innych jednostek.



## Kontrola po kolejnej aktualizacji

21 grudnia 2026 r. przetworzono dodatkowe 20 dokumentów OAM. Ponowne porównania objęły 26 123 raporty z 359 emitentów i nie wykazały par o skali spełniającej kryteria audytu. [Wynik przesiewu](audyt-skali-po-aktualizacji.json) i [sygnały dynamiki](audyt-skali-zmiany-po-aktualizacji.json) zachowano dla odtwarzalności.

## Korekty po pełnym uzupełnieniu archiwum KNF

Przesiew 33 468 raportów ujawnił 78 par z podejrzeniem błędu skali. Analiza zachowanych pozycji źródłowych, nagłówków i danych porównawczych potwierdziła przypadki w 31 raportach. Wprowadzono 18 reguł grupowania tysięcy, 10 reguł jednostki formularza oraz trzy reguły skali ESEF. Dodatkowo rozpoznano zapis liczb ujemnych w nawiasach w formularzach z potwierdzonym formatem grupowania. Weryfikacja 549 porównywanych pozycji zakończyła się bez rozbieżności.

[Pełny opis, rejestr i dowody źródłowe](weryfikacja-skali-knf/README.md).

Ponowny przesiew po korekcie objął 33 468 raportów i zakończył się wynikiem 0 par spełniających kryterium błędu skali. Niezależny test dynamiki r/r pozostawił 245 sygnałów wymagających indywidualnej interpretacji. [Wyniki przesiewu i dynamiki](weryfikacja-skali-knf/README.md).

## Kontrola dynamiki rok do roku

W ostatnim przesiewie 245 sygnałów obejmujących 39 emitentów i 90 kombinacji dwóch kolejnych lat rozstrzygnięto 243 błędy danych oraz dwa potwierdzone sygnały SATIS GROUP. W czterech iteracjach skorygowano 293 formularze i 15 dokumentów PDF. Pełny audyt 33 468 raportów zakończył się wynikiem zero par spełniających kryterium rozbieżności skali. [Metodyka, rejestr i dokumentacja kontroli dynamiki](weryfikacja-dynamiki/README.md).
