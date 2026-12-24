"""Verify the 78 documented scale comparisons against the corrected database."""

import json
import math
import sqlite3
from pathlib import Path

from common import DB, ROOT

AUDIT_DIR = ROOT / "docs" / "weryfikacja-skali-knf"
XBRL_CONCEPTS = {
    "revenue": "Revenue",
    "operating_income": "ProfitLossFromOperatingActivities",
    "pretax_income": "ProfitLossBeforeTax",
    "net_income": "ProfitLoss",
    "net_income_parent": "ProfitLossAttributableToOwnersOfParent",
    "assets": "Assets",
    "assets_current": "CurrentAssets",
    "assets_noncurrent": "NoncurrentAssets",
    "equity": "Equity",
    "liabilities": "Liabilities",
    "liabilities_current": "CurrentLiabilities",
    "liabilities_noncurrent": "NoncurrentLiabilities",
    "inventory": "Inventories",
    "cash": "CashAndCashEquivalents",
    "operating_cash_flow": "CashFlowsFromUsedInOperatingActivities",
    "investing_cash_flow": "CashFlowsFromUsedInInvestingActivities",
    "financing_cash_flow": "CashFlowsFromUsedInFinancingActivities",
}


def read_values(db, filing_id, representation, role, currency, scope, metric):
    if representation == "XBRL":
        query = """
            SELECT numeric_value FROM xbrl_facts
            WHERE filing_id=? AND concept=? AND context_end=?
              AND unit_name=? AND dimensions='[]'
        """
        args = (filing_id, "ifrs-full:" + XBRL_CONCEPTS[metric], role, "iso4217:" + currency)
    else:
        query = """
            SELECT value_base FROM facts
            WHERE filing_id=? AND metric=? AND role=? AND scope=? AND currency=?
        """
        args = (filing_id, metric, role, scope, currency)
    return [value for (value,) in db.execute(query, args) if value is not None]


def main():
    records = json.loads((AUDIT_DIR / "pary-przed-korekta.json").read_text(encoding="utf-8"))
    results = []
    with sqlite3.connect(f"file:{DB.as_posix()}?mode=ro", uri=True) as db:
        for record in records:
            for item in record["metryki"]:
                metric = item["metric"]
                values = read_values(db, record["filing_id"], record["typ_reprezentacji"],
                                     record["rola"], record["waluta_po"], record["scope"], metric)
                reference_values = read_values(db, record["reference_id"], record["reference_type"],
                                               record["reference_role"], record["reference_currency"],
                                               record["scope"], metric)
                matching = [value for value in values
                            if math.isclose(value, item["po"], rel_tol=1e-10, abs_tol=.001)]
                reference = [value for value in reference_values
                             if math.isclose(value, item["porownanie"], rel_tol=1e-10, abs_tol=.001)]
                results.append({"nr": record["nr"], "filing_id": record["filing_id"],
                                "metric": metric, "expected": item["po"],
                                "found": matching[0] if matching else None,
                                "reference_expected": item["porownanie"],
                                "reference_found": reference[0] if reference else None,
                                "ok": bool(matching and reference)})
    (AUDIT_DIR / "kontrola-pozycji.json").write_text(
        json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    failures = [result for result in results if not result["ok"]]
    print(f"Targeted checks: {len(results)}. Failures: {len(failures)}.")
    for result in failures:
        print(result)
    return int(bool(failures))


if __name__ == "__main__":
    raise SystemExit(main())
