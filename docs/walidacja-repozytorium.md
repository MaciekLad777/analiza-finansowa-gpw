# Kontrola wersji repozytorium

Wersja publikacyjna została przygotowana na podstawie publicznego raportu z 30 grudnia 2026 r. Eksport kalendarza odtworzono z katalogu publikacji i porównano bajt po bajcie z plikiem użytym w raporcie.

| Kontrola | Wynik |
|---|---|
| Testy regresji Python | 18/18 |
| Składnia skryptów PowerShell | poprawna |
| Konfiguracja ścieżki danych Power BI | poprawna, przetestowana ze ścieżką zawierającą spację |
| Struktura PBIP/PBIR/TMDL | 9 stron, 197 wizualizacji, 0 błędów |
| Reguły projektowe Fab Inspector | 9 udokumentowanych zaleceń prezentacyjnych |
| Wewnętrzne odnośniki Markdown | brak niedostępnych plików |
| Zakres danych repozytorium | metadane katalogów, reguły i wybrane dowody audytowe |

Definicja raportu zachowuje identyfikatory, zapytania wizualizacji i model semantyczny z wersji publicznej. Parametr ścieżki Power Query ma domyślną, przenośną wartość konfiguracji. Po klonowaniu `configure-powerbi.ps1` przypisuje rzeczywistą ścieżkę użytkownika.

Testy lokalnego modelu na pełnym zbiorze, liczby obserwacji i dowody odzysku danych opisuje [końcowy audyt](koncowa-walidacja/README.md). Pełny import z pobranych danych wykonuje się po przygotowaniu lokalnego archiwum według [instrukcji uruchomienia](aktualizacja-walidacja.md). Zrzuty przedstawiają zweryfikowaną, działającą migawkę Desktop.
