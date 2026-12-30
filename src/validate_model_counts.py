"""Reconcile imported Power BI table grain with the exported CSV snapshot."""
import csv
import json
import sys
from pathlib import Path

from compare_dax_results import rows

EXPORT = Path(__file__).parent.parent / "data/export"
TABLES = {
    "Spolki": "spolki_analityczne.csv",
    "Finanse": "analiza_finansowa.csv",
    "Notowania": "notowania.csv",
    "Publikacje": "reakcje_na_raporty.csv",
    "Pochodzenie": "pochodzenie_danych.csv",
    "Pokrycie": "pokrycie_71_miar.csv",
}


def csv_count(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.reader(stream, delimiter=";")
        headers = next(reader)
        return sum(1 for _ in reader), headers


def main(path):
    actual = next(rows(path))
    expected = {}
    for key, name in TABLES.items():
        count, headers = csv_count(EXPORT / name)
        expected[key] = count
        if key == "Pokrycie":
            # Power Query unpivots the six coverage contexts per measure.
            expected["KontekstyPokrycia"] = count * len(set(headers) - {"Miara", "Grupa", "Status"})
    actual_counts = {key: int(actual[key]) for key in expected}
    mismatches = [key for key, count in expected.items() if actual_counts[key] != count]
    result = {"expected": expected, "actual": actual_counts, "mismatches": mismatches}
    Path(path).with_suffix(".json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False))
    return int(bool(mismatches))


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1]))
