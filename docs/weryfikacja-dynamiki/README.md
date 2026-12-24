# Weryfikacja nietypowych zmian rok do roku

Po kontroli skali wykryto 245 sygnałów zmian rok do roku w analogicznych kontekstach okresu, waluty i konsolidacji. Przesiew wymagał zgodnego kierunku odchylenia co najmniej trzech pozycji, a wielkość zmiany wskazywała na możliwy błąd jednostki. Sygnały objęły 39 emitentów i 90 kombinacji emitenta oraz dwóch lat. Materiał porównawczy rozszerzono do 1 611 raportów.

Rozstrzygnięcia oparto na nagłówkach jednostek, surowych kwotach, zgodności reprezentacji PLN/EUR, okresach i równoległych publikacjach. Każda korekta dotyczy konkretnego dokumentu źródłowego.

| Przyczyna | Raporty formularzowe |
|---|---:|
| Wartości w pełnych PLN zamiast tysięcy | 87 |
| Kropka jako separator tysięcy | 97 |
| Przecinek jako separator tysięcy | 57 |
| Wartości w mln PLN zamiast tys. PLN | 51 |
| Nieprawidłowe przypisanie waluty | 1 |
| **Razem** | **293** |

Dodatkowo rozpoznano 15 dokumentów PDF BEST z konwencją grupowania tysięcy. Po każdej iteracji kontrolowano skutki korekt także w sąsiednich okresach.

| Iteracja | Skorygowane formularze narastająco | Sygnały w próbie |
|---|---:|---:|
| Przed korektami | 0 | 245 |
| 1 | 194 | 52 |
| 2 | 245 | 13 |
| 3 | 279 | 8 |
| 4 | 293 | 2 |

Pozostałe dwa sygnały dotyczą SATIS GROUP i tej samej rzeczywistej zmiany raportowanej w dwóch perspektywach. Za dziewięć miesięcy 2024 r. strata netto wynosiła 264 040 tys. PLN, a rok wcześniej 263 tys. PLN. Bilans i późniejsza publikacja porównawcza potwierdziły wartości. Zdarzenie pozostawiono w danych.

Źródła: [III kw. 2023](https://www.gpw.pl/komunikat?geru_id=431514), [III kw. 2024](https://www.gpw.pl/komunikat?geru_id=456064), [III kw. 2025](https://www.gpw.pl/komunikat?geru_id=477209).

## Przykładowe rozstrzygnięcia

- 11 bit studios, III kwartał 2025 r. – kwota przychodów 101 310 402 PLN jest podana w pełnych złotych; wcześniejsze przypisanie mnożnika 1 000 zmieniało skalę o trzy rzędy wielkości.
- Amica, III kwartał 2020 r. – zapis 2 133,4 mln PLN odpowiada 2 133 400 000 PLN.
- Mo-Bruk, I półrocze 2013 r. – kolumny PLN i EUR mają różne jednostki, co wymaga niezależnych mnożników.
- Bank Pekao, I kwartał 2024 r. – kapitał akcjonariuszy jednostki dominującej i udziały niedające kontroli tworzą odrębne składniki kapitału własnego.

W próbie 39 spółek po rekonstrukcji wzrosła liczba kontekstów do 6 191 z 6 147. Zmieniło się 7 507 wartości w 980 wspólnych kontekstach. Pełny audyt całego zbioru nie wykazał błędów w pierwotnym teście skali.

## Odtworzenie i dowody

Reguły są zapisane w [`seed/verified_yoy_corrections.json`](../../seed/verified_yoy_corrections.json). Skrypt `preview_yoy.py` przygotowuje próbę na podstawie początkowych sygnałów, `verify_yoy_patches.py` sprawdza poprawki w bazie, a `compare_yoy_flags.py` porównuje klasyfikacje po ponownym eksporcie.

- [Pierwotne sygnały](sygnaly-przed.json)
- [Powiązanie sygnałów z dokumentami](sygnaly-z-powiazaniem.json)
- [Rejestr korekt formularzy](rejestr-formularzy.csv)
- [Rozstrzygnięcia 245 sygnałów](rozstrzygniecia.csv)
- [Kontrola reguł po korekcie](kontrola-regul-po.json)
- [Przesiew skali](audyt-skali-po-korekcie.json) i [dwa pozostałe sygnały](sygnaly-po-korekcie.json)
- [Weryfikacja DAX historyczna](porownanie-historyczne-dax.json)

Pełne archiwum surowych dokumentów i roboczych zrzutów audytowych jest przechowywane lokalnie; rejestry zawierają identyfikatory potrzebne do odtworzenia pobierania i powtórzenia kontroli.
