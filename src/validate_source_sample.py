"""Compare the exported financial data with independently checked issuer figures."""
from pathlib import Path
from argparse import ArgumentParser
from compare_dax_results import rows as dax_rows, iso, value as dax_value
import csv
import json
import math

ROOT = Path(__file__).resolve().parent.parent

def load_dax(path):
    return {(r["ISIN"], iso(r["period_end"])): r for r in dax_rows(path)}

def main():
    parser = ArgumentParser()
    parser.add_argument("--dax", type=Path, help="CSV z zapytania docs/test-zrodlowy.dax")
    args = parser.parse_args()
    dax = load_dax(args.dax) if args.dax else None
    sample = json.loads((ROOT / "seed/source-validation.json").read_text(encoding="utf-8-sig"))
    with (ROOT / "data/export/analiza_finansowa.csv").open(encoding="utf-8-sig", newline="") as stream:
        rows = {(r["isin"], r["period_end"]): r for r in csv.DictReader(stream, delimiter=";")
                if r["scope"] == "consolidated" and r["currency"] == "PLN" and r["perspective"] == "Rok"}
    checks = []
    for item in sample:
        row = rows.get((item["isin"], item["period_end"]), {})
        dax_row = dax.get((item["isin"], item["period_end"]), {}) if dax is not None else {}
        for metric, expected in item["values"].items():
            actual = float(row[metric]) if row.get(metric) else None
            tolerance = item.get("metric_tolerances_pln", {}).get(metric, item["tolerance_pln"])
            dax_actual = dax_value(dax_row.get(metric))
            dax_ok = dax is None or (actual is not None and dax_actual is not None and math.isclose(actual, dax_actual, rel_tol=1e-10, abs_tol=0.01))
            checks.append({"symbol":item["symbol"], "isin":item["isin"], "period_end":item["period_end"],
                           "metric":metric, "expected":expected, "actual":actual,
                           "tolerance_pln":tolerance, "source":item["source"], "note":item.get("note"),
                           "dax_actual":dax_actual, "dax_ok":dax_ok if dax is not None else None,
                           "ok":dax_ok and actual is not None and math.isclose(actual, expected, rel_tol=0, abs_tol=tolerance)})
    result = {"companies":len(sample), "checks":len(checks), "dax_verified":dax is not None, "failures":sum(not r["ok"] for r in checks), "results":checks}
    (ROOT / "docs/walidacja-zrodlowa.json").write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Emitenci: {result['companies']}; pozycje: {result['checks']}; rozbieżności: {result['failures']}")
    for check in checks:
        if not check["ok"]:
            print(check)
    return int(bool(result["failures"]))

if __name__ == "__main__":
    raise SystemExit(main())
