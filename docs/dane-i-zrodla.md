# Dane i źródła

Repozytorium zawiera kod analizy, definicję raportu, wpisy katalogowe emitentów i publikacji, źródłowo zweryfikowane reguły korekt oraz wybrane dowody kontroli. Pełna baza SQLite, archiwum dokumentów, dane dziennych notowań i kompletne pliki wynikowe są przechowywane lokalnie i odtwarzane przez pipeline.

## Źródła

- [GPW — lista spółek](https://www.gpw.pl/spolki)
- [GPW — komunikaty ESPI](https://www.gpw.pl/komunikaty)
- [GPW — archiwum notowań](https://www.gpw.pl/archiwum-notowan)
- [KNF — oficjalny mechanizm przechowywania informacji OAM](https://moam.knf.gov.pl/moam.nsf)
- [IFRS — MSR 34](https://www.ifrs.org/issued-standards/list-of-standards/ias-34-interim-financial-reporting/)
- [IFRS — MSR 7](https://www.ifrs.org/issued-standards/list-of-standards/ias-7-statement-of-cash-flows/)

Przy dalszym wykorzystaniu danych, w szczególności ich dystrybucji, obowiązują warunki właściwych dostawców. Informacje o zasadach dostępu do danych rynkowych publikuje [GPW](https://www.gpw.pl/dane-rynkowe). Skrypt aktualizacji danych w repozytorium prywatnym znajduje się w katalogu `automation/` jako przykład konfiguracji. Publikacja pełnego archiwum wymaga odrębnego sprawdzenia warunków jego dystrybucji.

Katalog `seed/` przechowuje identyfikatory i adresy publikacji wykorzystywane do ponownego odczytu oraz rejestry wyjątków normalizacyjnych. Przykłady kwot w dokumentacji służą wyjaśnieniu sposobu weryfikacji danych sprawozdawczych. Podglądy raportu przedstawiają konkretną migawkę obliczeń.
