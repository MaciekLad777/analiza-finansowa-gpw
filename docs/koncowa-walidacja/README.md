# Końcowa kontrola jakości danych i raportu

> Audyt historyczny wcześniejszej wersji. Zakres aktualnego raportu przedstawia [opis modelu](../raport-power-bi.md).

**Data kontroli:** 23 grudnia 2026 r.

## 1. Audyt ośmiu historycznych błędów KNF OAM

Ponownie sprawdzono wszystkie osiem dokumentów, w tym strony katalogowe, adresy pakietów zwracane przez oficjalny mechanizm pobierania i odpowiedzi serwera. Trzy pakiety zawierały uszkodzenia techniczne, pięć adresów nie udostępniało pliku (HTTP 404). Zwykła kolejka nie podejmowała kolejnej próby, ponieważ każdy rekord miał już trzy nieudane pobrania.

| Emitent | Publikacja OAM | Wynik kontroli | Dostępność alternatywnych danych |
|---|---|---|---|
| Bogdanka | 31.08.2010 | 404 | GPW 118842, PSr 2010 H1, 168 odczytanych komórek |
| ZUE | 31.08.2011 | 404 | GPW 141806, PSr 2011 H1, 140 komórek |
| PZU | 10.09.2020 | 404 | GPW 359780, H1 2020, 114 komórek; powiązany starszy raport OAM za H1 2018 |
| Selvita | 10.09.2020 | Odzysk z części pakietu | 186 komórek; zgodność 36/36 wspólnych pozycji z GPW 359781 |
| Grupa Azoty | 10.09.2020 | 404 | GPW 359777, H1 2020, 138 komórek; powiązany starszy raport OAM za H1 2018 |
| Rawlplug | 26.08.2022 | Odzysk z części pakietu | 140 komórek, 390 komórek tabel PDF; zgodność 21/21 wspólnych pozycji z GPW 403315 |
| Lentex | 26.08.2022 | 404 | GPW 403314, H1 2022, 90 komórek; powiązany starszy raport OAM za H1 2018 |
| Otmuchów | 28.04.2023 | Odzysk niezależnych, poprawnych elementów pakietu RR 2022 | 76 komórek, potwierdzona korekta waluty PLN |

W przypadku odpowiedzi 404 dodatkowe odczyty przez linki oficjalnego formularza i warianty adresu pobierania nie zwróciły pakietów. Zachowano status błędu źródła. Raporty GPW dostarczają dane dla spółki i okresu, a powiązane raporty OAM są rejestrowane osobno, ponieważ ich okresy mogą różnić się od daty publikacji korekty. Dane z innego dokumentu zachowują własny identyfikator i ślad pochodzenia.

### Metoda odzysku

Pakiety Selvity i Rawlplugu mają uszkodzony strumień zewnętrznego ZIP. Odczytano zachowany prefiks wewnętrznego kontenera. Każdy zachowany element musiał mieć kompletny strumień DEFLATE, podpisany deskryptor ZIP, zgodną sumę CRC-32 i zgodne rozmiary skompresowane oraz nieskompresowane. Dodatkowo sprawdzono warstwę gzip tam, gdzie występowała. Niepełne pliki PDF wykluczono. W Rawlplugu drugi, niezależnie kompletny dokument finansowy pozwolił odzyskać 390 komórek PDF. Otmuchów zawierał jeden uszkodzony załącznik XHTML, podczas gdy formularze i pozostałe załączniki przechodziły kontrolę integralności. Odzyskane pozycje są zapisywane z identyfikatorem publikacji OAM i skrótem SHA-256 oryginalnej odpowiedzi serwera. Ostrzeżenie o niepełnej dostępności pozostaje w katalogu źródłowym.

Otmuchów RR 2022 zawiera nagłówek `zł` i `w tys. EUR`, a kwota 258 474 z pierwszej kolumny odpowiada 258 474 tys. PLN w publikacji GPW 415366. Analogicznie potwierdzono EBIT −1 999 tys. PLN, zysk netto −6 305 tys. PLN, CFO 16 220 tys. PLN, aktywa 190 718 tys. PLN i kapitał własny 102 764 tys. PLN. Pierwsze kolumny oznaczono jako PLN z mnożnikiem 1 000, zachowując EUR dla oddzielnych kolumn przeliczeniowych. Reguła odnosi się do konkretnego identyfikatora publikacji.

Weryfikacja zastępczych sprawozdań oraz zapytanie do rzeczywistego modelu DAX dla odzyskanych historycznych okresów ujawniły siedem dodatkowych dokumentów z niepełnym nagłówkiem walutowym (pierwsza kolumna `w tys.`, druga `w tys. EUR`). Po sprawdzeniu sprawozdań emitentów ponownie przetworzono dokumenty z przypisaniem pierwszej kolumny do PLN. Oryginalne wartości w EUR pozostały przypisane do osobnych ról porównawczych.

| Dokument | Przychody w źródle (tys. PLN) | Potwierdzenie |
|---|---:|---|
| GPW:359777 – Grupa Azoty, H1 2020 | 5 372 618 | [Wybrane dane finansowe emitenta](https://www.bankier.pl/static/att/emitent/2020-09/Selected_financial_data_H12020_202009101509320914.pdf#page=2) |
| OAM:1C96365F9635407BC12582F8000AF182 – Grupa Azoty, H1 2018 | 4 877 029 | [Sprawozdanie skonsolidowane emitenta](https://financialfilings.com/filings/grupaazoty/interim-quarterly-report/2018/6365692/) |
| GPW:403314 – Lentex, H1 2022 | 198 988 | [Skonsolidowane sprawozdanie półroczne Lentex](https://www.lentex.pl/wp-content/uploads/2022/08/Raport-2Q-2022.pdf#page=6) |
| GPW:403315 i OAM:6488F9D7867049D3C12588AA002183CA – Rawlplug, H1 2022 | 628 198 | [Sprawozdanie Zarządu Rawlplug](https://company.rawlplug.com/wp-content/uploads/2022/08/GK-Rawlplug_SZ_2022Q2_sig.pdf#page=14) |
| GPW:359781 i OAM:9CC074DF58E4C946C12585DF001F280E – Selvita, H1 2020 | 65 149 | [Sprawozdanie Selvita z danymi porównawczymi](https://www.pb.pl/static/att/emitent/2021-09/Skonsolid-Sprawozdania-MSSF-wg-UE-30-06-2021-GK-Selvita_202109221311491001.pdf#page=5) |

Kontrola dokumentów zastępczych i korekta waluty dotyczą dokładnie analizowanych publikacji. Skorygowane nagłówki są obsługiwane przy każdym ponownym pobraniu przez reguły `VERIFIED_UNIT_OVERRIDES`. Dodatkowo w dwóch formularzach Selvita poprawiono mapowanie semantyczne. Wartość sprzedaży pozostaje przychodem (65 149 tys. PLN), a pozostałe przychody operacyjne i przychody operacyjne ogółem otrzymały odmienne kody. Eliminuje to konflikt kilku kategorii przychodów w jednej pozycji analitycznej. [Dowód mapowania](selvita-przychody.json).

Wstępne przebiegi przerwano przed zatwierdzeniem eksportu, gdy odnajdowano kolejne potwierdzone niezgodności. Po pełnej normalizacji bazy, kontroli rachunkowej i odświeżeniu modelu wykonano dodatkowe odczytowe zapytanie DAX dla historycznych okresów. Wykazało ono dwa pozostałe przypadki waluty EUR w modelu. Po ponownym przetworzeniu dokładnie czterech dokumentów i kontroli reguł normalizacyjnych dla tych rekordów, końcowy eksport skorzystał z przygotowanej i zweryfikowanej bazy, ponawiając rekonstrukcję i wszystkie kontrole analityczne. Standardowa ścieżka aktualizacji nadal wykonuje pełną migrację normalizacyjną.

**Dowody:** [diagnoza pakietów](oam-diagnostyka.json), [alternatywne ścieżki dostępu](oam-alternatywy.json), [powtórne pobrania](oam-proby-pakietow.json), [protokoły odzysku](oam-odzysk.json), [alternatywne raporty w bazie](oam-rozstrzygniecia.json), [porównanie pozycji z GPW](oam-porownanie-gpw.json), [walidacja Otmuchowa](otmuchow-waluta.json) oraz [korekty walut dokumentów alternatywnych](waluta-raportow-alternatywnych.json).

## 2. Kontrola 18 zaleceń wizualnych

| Reguła Fab Inspector | Przed | Po | Decyzja |
|---|---:|---:|---|
| Użycie kolorów motywu | 9 | 0 | Powiązano 409 ustawień w 179 wizualizacjach z paletą motywu GPW. |
| Liczba pól w tabelach | 7 | 7 | Zachowano komplet miar, identyfikatory oraz możliwość porównania w jednym wierszu. |
| Ukrycie strony drill-through | 1 | 1 | Profil emitenta jest funkcjonalną stroną raportu i musi być dostępny także z głównej nawigacji. |
| Wysokość stron | 1 | 1 | Zachowano układ 1920 × 1080 z ustawieniem FitToPage. Kontrola renderowania wszystkich stron potwierdziła ich pełną widoczność. |
| Błędy walidacji definicji | 0 | 0 | Zgodność schematu oraz identyfikatorów stron i wizualizacji. |
| **Łącznie zalecenia** | **18** | **9** | **9 usunięto, 9 ze świadomą decyzją projektową.** |

Reguła tabel ma domyślną granicę sześciu pól. Dotyczy siedmiu tabel szczegółowych, które zawierają 8–11 kolumn, z czego część stanowią identyfikatory emitenta i okresu. Sprawdzenie zrzutów wszystkich dziewięciu stron potwierdziło czytelność nagłówków i danych, dostępność kontrolek i brak uciętych stron. Przewijanie wewnątrz tabel/macierzy pozwala przeglądać dalsze rekordy. Usunięcie miar lub rozdzielenie ich między oddzielne tabele utrudniłoby analizę między kolumnami.

Zachowano 9 stron, 197 wizualizacji, wszystkie identyfikatory, pozycje, zapytania wizualne i konfiguracje filtrów. Test renderowania wykrył również przesunięcie indeksów kolorów natywnej palety Desktop o dwie pozycje. Powiązania skorygowano i ponownie zweryfikowano wszystkie strony. Kolory nagłówków, kart, selektorów i nawigacji odpowiadają pierwotnej, uzgodnionej stylistyce.

**Dowody:** [walidacja PBIR i Fab Inspector](walidacja-pbir.log), [porównanie struktury raportu](walidacja-struktury.json).

## 3. Regresja i walidacja danych

Testy regresji obejmują poprzednie zasady ekstrakcji i aktualizacji oraz nową kontrolę integralności odzyskiwanych elementów ZIP. Syntetyczny przypadek potwierdza odrzucenie elementu z fałszywą sumą CRC albo niekompletnym deskryptorem. Dodatkowe testy sprawdzają zachowanie obu kolumn dla ośmiu skorygowanych dokumentów i odrębne mapowanie przychodów ze sprzedaży od pozostałych przychodów operacyjnych.

Wyniki 18/18 testów zachowano w [dzienniku](testy-regresji.log).

| Kontrola końcowa | Wynik |
|---|---:|
| Emitenci | 359 |
| Notowania | 1 614 146 |
| Raporty okresowe w katalogu | 43 451 |
| Raporty OAM z odczytanymi danymi | 14 557 (+3) |
| Niedostępne pakiety OAM | 5 (wcześniej 8) |
| Konteksty finansowe | 54 769 (+12 względem poprzedniej migawki) |
| Wiersze pochodzenia danych | 738 872 (+423) |
| Zgodność rekonstrukcji kwartalnej | 49 783/49 783 |
| SQLite quick_check / naruszenia kluczy obcych | `ok` / 0 |
| Miary z danymi historycznymi | 71/71 |
| Zgodność liczebności modelu z eksportem | 7/7 |
| Porównane wartości DAX i Python | 73 105 zgodnych, 0 rozbieżności |
| Próba niezależnych pozycji źródłowych | 24/24 |
| Dodatkowa kontrola 11 historycznych kontekstów | 66/66 wartości, wszystkie w PLN |
| Testy regresji | 18/18 |

Końcowy model potwierdził przychody w PLN dla pięciu weryfikowanych spółek i okresów, w tym 628 198 tys. PLN Rawlplugu oraz 65 149 tys. PLN Selvity. Zgodność pozostałych pozycji sprawdzono również w przypadku braków danych. Rozliczenie dostępności źródeł alternatywnych wykazało obecność kontekstu PLN dla każdego z ośmiu zweryfikowanych powiązań. Braki pojedynczych składników pozostają jawne w raporcie.

Po końcowym odświeżeniu wykonano ponowny przegląd renderowania wszystkich dziewięciu stron, zapisano raport o 23:11:24 i zamknięto Desktop. Po ponownym otwarciu zapisanej migawki (28 037 515 bajtów) odczytano te same liczebności, ponownie uzgodniono 73 105 wyników DAX, 24 pozycje źródłowe i 66 wartości historycznych. Stan projektu jest zapisany, a widoczny raport zawiera dziewięć stron. [Potwierdzenie zapisu](zapis-pbip.json) i [wynik po ponownym otwarciu](po-ponownym-otwarciu.log).

**Dowody:** [kontrola SQLite](sqlite.json), [eksport końcowy](export-ostateczny2.log), [odświeżenie i uzgodnienie DAX](odswiezenie-ostateczne2.log), [liczebności modelu](liczniki.json), [kontrola 11 historycznych kontekstów](odzysk-historyczny.json), [pokrycie dokumentów alternatywnych](oam-pokrycie-alternatyw.json), [końcowa walidacja definicji](walidacja-pbir-final.log).
