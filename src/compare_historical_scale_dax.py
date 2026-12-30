"""Generate and compare historical DAX results for issuers covered by scale corrections."""

import argparse
import json
from math import isclose
from pathlib import Path

from audit_measures import EXPORT, read, row_values
from compare_dax_results import rows, value

ROOT = Path(__file__).resolve().parent.parent
AUDIT_DIR = ROOT / "docs" / "weryfikacja-skali-knf"
MEASURES = (
    "Przychody", "EBIT", "Zysk netto", "Zysk netto jednostki dominującej",
    "Zysk przed opodatkowaniem", "Aktywa", "Aktywa obrotowe", "Aktywa trwałe",
    "Kapitał własny", "Zobowiązania", "Zobowiązania krótkoterminowe",
    "Zobowiązania długoterminowe", "Środki pieniężne", "Zapasy", "CFO", "CFI", "CFF",
    "Marża operacyjna", "Marża netto", "ROA", "ROE", "Current Ratio",
    "Ogólne zadłużenie", "Cash Conversion Ratio", "FCF",
)


def issuers():
    pairs = json.loads((AUDIT_DIR / "pary-przed-korekta.json").read_text(encoding="utf-8"))
    return {pair["isin"] for pair in pairs}


def generate():
    quoted = ", ".join(f'"{issuer}"' for issuer in sorted(issuers()))
    expressions = ",\n    ".join(f'"{measure}", [{measure}]' for measure in MEASURES)
    query = f'''EVALUATE
FILTER(SUMMARIZECOLUMNS(
    'Finanse'[period_id], 'Spółki'[ISIN],
    TREATAS({{{quoted}}}, 'Spółki'[ISIN]),
    TREATAS({{"PLN"}}, 'Finanse'[currency]),
    FILTER(ALL('Finanse'[period_end]), 'Finanse'[period_end]>=DATE(2005,1,1) && 'Finanse'[period_end]<DATE(2022,1,1)),
    "_rows", COUNTROWS('Finanse'),
    {expressions}
), [_rows] > 0)
ORDER BY 'Finanse'[period_id]
'''
    (AUDIT_DIR / "test-historyczny.dax").write_text(query, encoding="utf-8")


def compare(dax_path):
    selected = issuers()
    firms = {row["isin"]: row for row in read(EXPORT / "spolki_analityczne.csv")}
    expected = {row["period_id"]: row_values(row, firms[row["isin"]]["group"])
                for row in read(EXPORT / "analiza_finansowa.csv")
                if row["isin"] in selected and row["currency"] == "PLN"
                and "2005-01-01" <= row["period_end"] < "2022-01-01"}
    missing = set(expected)
    extra = []
    mismatches = []
    checks = 0
    for row in rows(dax_path):
        period_id = row["period_id"]
        if period_id not in missing:
            extra.append(period_id)
            continue
        missing.remove(period_id)
        for measure in MEASURES:
            exp = expected[period_id].get(measure)
            actual = value(row.get(measure))
            checks += 1
            if (exp is None) != (actual is None) or (exp is not None and actual is not None
                    and not isclose(exp, actual, rel_tol=1e-8, abs_tol=1e-6)):
                mismatches.append({"period_id": period_id, "measure": measure,
                                   "expected": exp, "actual": actual})
    result = {"contexts": len(expected), "checks": checks, "mismatches": mismatches,
              "missing": sorted(missing), "extra": extra}
    (AUDIT_DIR / "porownanie-historyczne-dax.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Contexts: {len(expected)}. Checks: {checks}. Mismatches: {len(mismatches)}. "
          f"Missing: {len(missing)}. Extra: {len(extra)}.")
    return int(bool(mismatches or missing or extra))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dax", type=Path)
    args = parser.parse_args()
    if args.dax:
        return compare(args.dax)
    generate()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
