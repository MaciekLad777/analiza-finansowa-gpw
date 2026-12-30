"""Check historical periods affected by the OAM recovery against live DAX."""
import csv
import json
import math
import sys
from pathlib import Path

from compare_dax_results import rows, iso, value

ROOT = Path(__file__).parent.parent
PROOF = ROOT / "docs/koncowa-walidacja"
CONTEXTS = {
    ("PLLWBGD00016", "2010-06-30", "Narastająco"),
    ("PLZUE0000015", "2011-06-30", "Narastająco"),
    ("PLPZU0000011", "2018-06-30", "Narastająco"),
    ("PLPZU0000011", "2020-06-30", "Narastająco"),
    ("PLZATRM00012", "2018-06-30", "Narastająco"),
    ("PLZATRM00012", "2020-06-30", "Narastająco"),
    ("PLLENTX00010", "2018-06-30", "Narastająco"),
    ("PLLENTX00010", "2022-06-30", "Narastająco"),
    ("PLSLVCR00029", "2020-06-30", "Narastająco"),
    ("PLKLNR000017", "2022-06-30", "Narastająco"),
    ("PLZPCOT00018", "2022-12-31", "Rok"),
}
METRICS = ("revenue", "operating_income", "net_income", "assets", "equity", "operating_cash_flow")
SOURCE_REVENUE = {
    ("PLKLNR000017", "2022-06-30", "Narastająco"): 628198000,
    ("PLSLVCR00029", "2020-06-30", "Narastająco"): 65149000,
    ("PLZATRM00012", "2018-06-30", "Narastająco"): 4877029000,
    ("PLZATRM00012", "2020-06-30", "Narastająco"): 5372618000,
    ("PLLENTX00010", "2022-06-30", "Narastająco"): 198988000,
}


def key(row):
    return row["isin"], iso(row["period_end"]), row["perspective"]


def query():
    predicates = []
    for isin, end, perspective in sorted(CONTEXTS):
        year, month, day = map(int, end.split("-"))
        predicates.append(f"('Finanse'[isin]=\"{isin}\" && 'Finanse'[period_end]=DATE({year},{month},{day}) && 'Finanse'[perspective]=\"{perspective}\")")
    columns = ("isin", "period_end", "perspective", "scope", "currency", *METRICS)
    selection = ",\n".join(f'"{column}",\'Finanse\'[{column}]' for column in columns)
    dax = "EVALUATE SELECTCOLUMNS(FILTER('Finanse',\n" + " ||\n".join(predicates) + "),\n" + selection + ")\n"
    (PROOF / "odzysk-historyczny.dax").write_text(dax, encoding="utf-8")


def compare(path):
    with (ROOT / "data/export/analiza_finansowa.csv").open(encoding="utf-8-sig", newline="") as stream:
        expected = {key(r): r for r in csv.DictReader(stream, delimiter=";") if key(r) in CONTEXTS}
    actual = {key(r): r for r in rows(path)}
    assert set(expected) == CONTEXTS, "Missing historical context in export"
    assert set(actual) == CONTEXTS, "Missing historical context in model"
    evidence = []
    for context in sorted(CONTEXTS):
        a, b = expected[context], actual[context]
        assert a["currency"] == b["currency"] == "PLN", (context, a["currency"], b["currency"])
        assert a["scope"] == b["scope"], context
        if context in SOURCE_REVENUE:
            observed = value(b["revenue"])
            assert observed is not None and abs(observed - SOURCE_REVENUE[context]) <= 1000, (context, observed)
        for metric in METRICS:
            ev, av = value(a[metric]), value(b[metric])
            match = ev is None and av is None or ev is not None and av is not None and math.isclose(ev, av, rel_tol=1e-10, abs_tol=0.01)
            evidence.append({"context": context, "metric": metric, "expected": ev, "actual": av, "ok": match})
    result = {"contexts": len(CONTEXTS), "checks": len(evidence), "mismatches": sum(not r["ok"] for r in evidence), "results": evidence}
    (PROOF / "odzysk-historyczny.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print({k: v for k, v in result.items() if k != "results"})
    return int(bool(result["mismatches"]))


if __name__ == "__main__":
    if len(sys.argv) == 1:
        query()
    else:
        raise SystemExit(compare(sys.argv[1]))
