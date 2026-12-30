"""Compare the coverage of all measures before and after the archive update."""
from pathlib import Path
import csv
import json
from argparse import ArgumentParser
from collections import Counter
from audit_measures import read, row_values, pos, complete

ROOT = Path(__file__).resolve().parent.parent
AUDIT = ROOT / "docs" / "uzupelnienie-knf"

def read_coverage(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return {row["Miara"]: row for row in csv.DictReader(stream, delimiter=";")}

def observation_counts(export):
    """Count eligible financial contexts and market events at their natural grains."""
    firms = {r["isin"]: r for r in read(export / "spolki_analityczne.csv")}
    counts = Counter()
    financial_contexts = Counter()
    available_sectors = set()
    for row in read(export / "analiza_finansowa.csv"):
        firm = firms[row["isin"]]
        context = (row["period_end"], row["perspective"], firm["sector"])
        financial_contexts[context] += 1
        values = row_values(row, firm["group"])
        for measure in values:
            counts[measure] += 1
        if "Marża operacyjna" in values:
            available_sectors.add(context)
            counts["Pozycja w branży – marża EBIT"] += 1
    counts["Mediana branży – marża EBIT"] = sum(financial_contexts[c] for c in available_sectors)
    quotes_by_company = Counter()
    for row in read(export / "notowania.csv"):
        if pos(row, "close"):
            counts["Kurs zamknięcia"] += 1
            quotes_by_company[row["isin"]] += 1
    counts["Zmiana kursu"] = sum(max(0, n - 1) for n in quotes_by_company.values())
    for row in read(export / "reakcje_na_raporty.csv"):
        for n in (1, 5, 20):
            if complete(row, f"close_{n}", "reference_close") and pos(row, "reference_close"):
                counts[f"Zmiana kursu po {n} sesjach"] += 1
        for measure, metric in (("P/E na publikacji rocznej","annual_eps"),
                                ("P/BV na publikacji rocznej","book_value_per_share")):
            if pos(row, metric) and pos(row, "valuation_close"):
                counts[measure] += 1
    return dict(counts)

def main():
    parser = ArgumentParser()
    parser.add_argument("--capture-before", type=Path, help="Eksport przed aktualizacją")
    args = parser.parse_args()
    if args.capture_before:
        baseline = observation_counts(args.capture_before)
        (AUDIT / "obserwacje-przed.json").write_text(json.dumps(baseline, ensure_ascii=False, indent=2), encoding="utf-8")
        print("Zachowano liczbę obserwacji sprzed aktualizacji.")
        return
    before = read_coverage(AUDIT / "pokrycie-przed.csv")
    after = read_coverage(ROOT / "data/export/pokrycie_71_miar.csv")
    if set(before) != set(after):
        raise ValueError("Zmienił się katalog miar; brak porównywalności.")
    contexts = ["Spółki – historia", "2025 FY", "2026 Q3", "2026 Q3 YTD", "2026 Q3 TTM", "Rynek – ostatni okres"]
    results = []
    summary = {}
    for context in contexts:
        gains = losses = unchanged = total_change = 0
        for measure, row in after.items():
            previous = before[measure][context]
            current = row[context]
            if not previous or not current:
                continue
            delta = int(current) - int(previous)
            results.append({"miara":measure,"grupa":row["Grupa"],"kontekst":context,
                            "przed":int(previous),"po":int(current),"zmiana":delta})
            gains += delta > 0
            losses += delta < 0
            unchanged += delta == 0
            total_change += delta
        summary[context] = {"wzrost":gains,"spadek":losses,"bez_zmian":unchanged,"suma_zmian_pokrycia":total_change}
    with (AUDIT / "porownanie-pokrycia.csv").open("w",encoding="utf-8-sig",newline="") as stream:
        writer=csv.DictWriter(stream,fieldnames=["miara","grupa","kontekst","przed","po","zmiana"],delimiter=";")
        writer.writeheader()
        writer.writerows(results)
    (AUDIT / "porownanie-pokrycia.json").write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding="utf-8")
    observations_before = json.loads((AUDIT / "obserwacje-przed.json").read_text(encoding="utf-8"))
    observations_after = observation_counts(ROOT / "data/export")
    with (AUDIT / "porownanie-obserwacji.csv").open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=["miara","grupa","przed","po","zmiana"], delimiter=";")
        writer.writeheader()
        for measure, row in after.items():
            previous = observations_before.get(measure, 0)
            current = observations_after.get(measure, 0)
            writer.writerow({"miara":measure,"grupa":row["Grupa"],"przed":previous,"po":current,"zmiana":current-previous})
    print(json.dumps(summary,ensure_ascii=False,indent=2))

if __name__ == "__main__":
    main()
