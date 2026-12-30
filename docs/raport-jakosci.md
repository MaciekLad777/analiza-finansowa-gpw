# Raport jakości danych

> Audyt historyczny wcześniejszej wersji. Zakres aktualnego raportu przedstawia [opis modelu](raport-power-bi.md).

Raport generowany automatycznie po eksporcie warstwy analitycznej.

## Kontrole techniczne

| Kontrola | Wynik |
|---|---:|
| Rekordy okresów | 54 769 |
| Spółki z danymi analitycznymi | 359 |
| Unikalne klucze okresu | 54 769 |
| Unikalne konteksty spółka  okres  perspektywa | 54 769 |
| Wiersze śladu pochodzenia | 738 872 |
| Zgodne tożsamości YTD | 49 783 |
| Niezgodne tożsamości YTD | 0 |
| Publikacje z kursem referencyjnym | 23 602 |

## Pokrycie wybranych okresów

| Okres | Perspektywa | Spółki | Przychody | EBIT | Zysk netto | CFO | EBITDA | CAPEX |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| 2025-12-31 | Rok | 316 | 285 | 303 | 310 | 314 | 87 | 137 |
| 2026-09-30 | Kwartał | 221 | 166 | 170 | 163 | 169 | 23 | 0 |
| 2026-09-30 | Narastająco | 300 | 226 | 238 | 235 | 246 | 40 | 3 |
| 2026-09-30 | Ostatnie 12 miesięcy | 266 | 194 | 209 | 203 | 212 | 37 | 2 |

Każda kolumna pokazuje spółki, dla których wystąpiła dana pozycja w danym okresie. Pokrycie wskaźników złożonych wymaga jednoczesnej obecności wszystkich składników.

## Przykład rekonstrukcji na danych rzeczywistych

| Spółka | Waluta | YTD poprzedni | YTD bieżący | Kwartał |
|---|---|---:|---:|---:|
| DECORA | PLN | 358 992 000.00 | 548 455 000.00 | 189 463 000.00 |
| TRAKCJA | PLN | 891 533 000.00 | 1 630 914 000.00 | 739 381 000.00 |
| QUANTUM | PLN | 28 047 000.00 | 41 245 000.00 | 13 198 000.00 |
| CIGAMES | PLN | 38 096 000.00 | 48 234 000.00 | 10 138 000.00 |
| ZUE | PLN | 396 721 000.00 | 671 178 000.00 | 274 457 000.00 |

Klucze okresów, dokładne wartości i identyfikatory źródeł są dostępne w plikach audytowych.

## Wynik kontroli

Tożsamości kwartalne są sprawdzane niezależnie na wspólnych okresach, walutach i zakresach. Brak rozbieżności oznacza zgodność tych równości w dostępnej próbie; nie potwierdza pełnego pokrycia sprawozdań.
