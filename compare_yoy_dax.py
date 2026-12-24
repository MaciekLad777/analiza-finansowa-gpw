"""DAX read-back of all historical financial contexts for reviewed issuers."""

import argparse
import json
from math import isclose
from pathlib import Path

from common import ROOT
from audit_measures import EXPORT, read, row_values
from compare_dax_results import rows, value
from compare_historical_scale_dax import MEASURES

AUDIT_DIR = ROOT / "docs" / "weryfikacja-dynamiki"


def issuers():
    signals = json.loads((AUDIT_DIR / "sygnaly-przed.json").read_text(encoding="utf-8"))
    return {signal["key"][0] for signal in signals}


def generate():
    selected = ", ".join(f'"{issuer}"' for issuer in sorted(issuers()))
    expressions = ",\n    ".join(f'"{measure}", [{measure}]' for measure in MEASURES)
    query = f'''EVALUATE
FILTER(SUMMARIZECOLUMNS(
    'Finanse'[period_id], 'Spółki'[ISIN],
    TREATAS({{{selected}}}, 'Spółki'[ISIN]),
    "_rows", COUNTROWS('Finanse'),
    {expressions}
), [_rows] > 0)
ORDER BY 'Finanse'[period_id]
'''
    (AUDIT_DIR / "test-historyczny-dax.dax").write_text(query, encoding="utf-8")


def compare(dax_path, output):
    selected = issuers()
    firms = {row["isin"]: row for row in read(EXPORT / "spolki_analityczne.csv")}
    expected = {row["period_id"]: row_values(row, firms[row["isin"]]["group"])
                for row in read(EXPORT / "analiza_finansowa.csv") if row["isin"] in selected}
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
            expected_value = expected[period_id].get(measure)
            actual_value = value(row.get(measure))
            checks += 1
            if (expected_value is None) != (actual_value is None) or (expected_value is not None
                    and actual_value is not None and not isclose(expected_value, actual_value, rel_tol=1e-8, abs_tol=1e-6)):
                mismatches.append({"period_id": period_id, "measure": measure, "expected": expected_value, "actual": actual_value})
    result = {"contexts": len(expected), "checks": checks, "mismatches": mismatches,
              "missing": sorted(missing), "extra": extra}
    output.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Contexts: {len(expected)}. Checks: {checks}. Mismatches: {len(mismatches)}. "
          f"Missing: {len(missing)}. Extra: {len(extra)}.")
    return int(bool(mismatches or missing or extra))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dax", type=Path)
    parser.add_argument("--output", type=Path, default=AUDIT_DIR / "porownanie-historyczne-dax.json")
    args = parser.parse_args()
    if args.dax:
        return compare(args.dax, args.output)
    generate()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
