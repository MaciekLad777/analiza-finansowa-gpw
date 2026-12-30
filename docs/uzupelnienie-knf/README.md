# Uzupełnienie archiwum KNF OAM

> Audyt historyczny wcześniejszej wersji. Zakres aktualnego raportu przedstawia [opis modelu](../raport-power-bi.md).

W fazie rozszerzania danych historycznych przetworzono kolejkę 7 404 raportów. Wykorzystano formularze, ESEF/iXBRL i PDF, zachowując identyfikatory źródłowe oraz status przetworzenia.

| Wynik kolejki | Raporty |
|---|---:|
| Prawidłowo odczytane | 7 395 |
| Bez rozpoznanych wartości liczbowych | 4 |
| Nieudany odczyt po trzech próbach | 5 |
| Oczekujące | 0 |

Przetwarzanie grupuje zapis raportów po cztery w jednej transakcji, ogranicza liczbę równocześnie przetwarzanych pakietów, przetwarza duże dane w pamięci i wykorzystuje wewnętrzną pamięć podręczną SQLite. Po przerwaniu niezatwierdzone pozycje pozostają w kolejce. Rozmiar bazy i archiwum można ograniczyć przez osobny katalog danych oraz lokalny eksport na podstawie migawki.

## Wpływ na kompletność

| Miara kompletności | Przed | Po |
|---|---:|---:|
| Konteksty finansowe | 53 431 | 54 695 |
| Emitenci z historią finansową | 358 | 359 |
| Powiązania z pozycjami źródłowymi | 682 745 | 734 886 |
| Miary dostępne historycznie | 71 | 71 |
| Zdarzenia publikacji | 23 407 | 23 600 |
| Notowania | 1 613 428 | 1 613 428 |

Dla 46 spośród 71 miar wzrosła liczba emitentów z co najmniej jedną obserwacją historyczną. Łącznie przybyły 123 kombinacje emitent–miara. Zliczenie dostępnych obserwacji w porównywalnych kontekstach wykazało wzrost dla 68 miar, brak zmian dla trzech, bez spadków. Łącznie przybyło 102 807 obserwacji miar, będących sumą różnych miar i perspektyw.

[Porównanie pokrycia](porownanie-pokrycia.csv) · [Porównanie liczby obserwacji](porownanie-obserwacji.csv)

Przesiew objął 33 468 raportów i wskazał 78 par z podejrzeniem błędu skali. Rozstrzygnięcia opisano w [audycie skali](../weryfikacja-skali-knf/README.md). W [końcowej kontroli](../koncowa-walidacja/README.md) odzyskano trzy wcześniej uszkodzone pakiety, a liczba niedostępnych źródeł OAM spadła z ośmiu do pięciu.
