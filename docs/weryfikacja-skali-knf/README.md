# Kontrola skali po uzupełnieniu archiwum KNF

Po przetworzeniu 7 404 raportów z KNF OAM przesiew objął zgodne okresy, zakresy konsolidacji, waluty i co najmniej trzy pozycje sprawozdawcze w każdej parze. Tolerancja porównania wielokrotności jednostek wynosiła 2,5%. Kontrola wskazała 78 par z podejrzeniem błędu skali w 10 spółkach.

| Przyczyna | Pary źródłowe | Raporty objęte regułą |
|---|---:|---:|
| Kropka jako separator tysięcy | 40 | 18 |
| Nieprawidłowa jednostka formularza | 24 | 10 |
| Brak mnożnika skali w ESEF | 14 | 3 |
| **Razem** | **78** | **31** |

Każdą parę sprawdzono w rzeczywistych dokumentach, porównując jednostki formularza, dane porównawcze oraz wartości prezentowane w równoległych walutach. Reguły przypisano do konkretnych identyfikatorów źródłowych, zachowując oryginalną wartość surową. Technika pozwala korygować jednostki i format bez ingerencji w rzeczywistą ekonomiczną zmianę wyniku.

Przykładowo kapitał własny BEST w 2010 r. w zapisie `24.585` tys. PLN odpowiada 24 585 000 PLN. W raporcie ATAL za 2020 r. wartość aktywów 2 792 686 tys. PLN potwierdza prawidłowy poziom 2 792 686 000 PLN. Z kolei przychody Agory za IV kwartał 2020 r. po właściwej rekonstrukcji wyniosły 224 356 000 PLN.

Po korektach 549 pozycji z 78 par zgadzało się z oczekiwanymi wartościami, a pełny przesiew 33 468 raportów nie wykazał par spełniających pierwotne kryterium błędu skali. Dalsza kontrola nietypowych zmian rok do roku jest opisana [tutaj](../weryfikacja-dynamiki/README.md).

## Odtworzenie

```powershell
.venv\Scripts\python.exe src/pipeline.py export
.venv\Scripts\python.exe src/verify_scale_78.py
.venv\Scripts\python.exe src/audit_scale.py --output data/audyt-skali.json --changes data/audyt-zmian.json
```

## Dowody

- [Rejestr 78 par i korekt](rejestr-korekt.csv)
- [Kwoty porównawcze i identyfikatory źródeł](pary-przed-korekta.json)
- [Kontrola 549 pozycji](kontrola-pozycji.json)
- [Wynik przesiewu po korekcie](audyt-po-korekcie.json)
- [Porównanie 71 miar DAX](porownanie-dax-71-miar.json)
- [Porównanie historyczne DAX](porownanie-historyczne-dax.json)
