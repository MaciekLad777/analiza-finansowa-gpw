"""Read-back verification of source-level corrections from the year-over-year audit."""

import argparse
import json
import math
import re
import sqlite3
from pathlib import Path

from common import DB, ROOT

AUDIT_DIR = ROOT / "docs" / "weryfikacja-dynamiki"


def expected_number(raw, separator=None):
    value = re.sub(r"\s", "", raw.strip()).replace("−", "-")
    if value.startswith("(") and value.endswith(")"):
        value = "-" + value[1:-1]
    if separator:
        groups = rf"[-+]?\d{{1,3}}(?:{re.escape(separator)}\d{{3}})+"
        if re.fullmatch(groups, value):
            value = value.replace(separator, "")
        elif separator == "," and re.fullmatch(r"[-+]?\d{1,3}(?:,\d{3})+(?:\.\d+)?", value):
            value = value.replace(",", "")
        elif "," in value:
            value = value.replace(".", "").replace(",", ".")
    elif "," in value:
        value = value.replace(".", "").replace(",", ".")
    try:
        return float(value)
    except ValueError:
        return None


def same(a, b):
    return a is None and b is None or (a is not None and b is not None
                                     and math.isclose(a, b, rel_tol=1e-10, abs_tol=.001))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--database", type=Path, default=DB)
    parser.add_argument("--output", type=Path, default=AUDIT_DIR / "kontrola-regul-po.json")
    args = parser.parse_args()
    records = json.loads((AUDIT_DIR / "rejestr-formularzy.json").read_text(encoding="utf-8"))
    pdf_rules = json.loads((ROOT / "seed/verified_yoy_corrections.json").read_text(encoding="utf-8"))["pdf_grouping"]
    failures = []
    count = 0
    pdf_count = 0
    quantified = 0
    currency_checks = 0
    with sqlite3.connect(f"file:{args.database.resolve().as_posix()}?mode=ro", uri=True) as db:
        db.row_factory = sqlite3.Row
        for record in records:
            filing_id = record["filing_id"]
            facts = db.execute("""SELECT sheet,row_no,column_no,raw_value,currency,unit_multiplier,
                                  numeric_value,value_base,role,metric FROM facts
                                  WHERE filing_id=? AND metric_kind IN ('flow','stock')""", (filing_id,))
            for fact in facts:
                count += 1
                raw = fact["raw_value"]
                is_percent = "%" in raw
                expected = expected_number(raw, record["separator"])
                multiplier = record["unit_multiplier"]
                if fact["role"].endswith("_eur"):
                    multiplier = record["eur_multiplier"] or multiplier
                expected_amount = expected * multiplier if expected is not None and multiplier is not None and not is_percent else None
                if expected is None and not is_percent:
                    # No value should have been synthesized from an unrecognized literal.
                    continue
                if not is_percent:
                    quantified += 1
                expected_currency = "EUR" if fact["role"].endswith("_eur") else record["correct_currency"]
                currency_ok = expected_currency is None or fact["currency"] == expected_currency
                if expected_currency:
                    currency_checks += 1
                if not same(expected_amount, fact["value_base"]) or not currency_ok:
                    failures.append({"filing_id": filing_id, "sheet": fact["sheet"], "row": fact["row_no"],
                                     "column": fact["column_no"], "raw": raw, "expected": expected_amount,
                                     "actual": fact["value_base"], "currency_expected": expected_currency,
                                     "currency_actual": fact["currency"]})
        for filing_id, separator in pdf_rules.items():
            for row in db.execute("""SELECT document,page,row_no,column_no,raw_value,numeric_value
                                     FROM pdf_statement_rows WHERE filing_id=? AND statement IN ('balance','cash_flow')""",
                                  (filing_id,)):
                value = expected_number(row["raw_value"], separator)
                if value is None:
                    continue
                pdf_count += 1
                if not same(value, row["numeric_value"]):
                    failures.append({"filing_id": filing_id, "document": row["document"], "page": row["page"],
                                     "row": row["row_no"], "column": row["column_no"], "raw": row["raw_value"],
                                     "expected": value, "actual": row["numeric_value"]})
    result = {"forms": len(records), "pdf_documents": len(pdf_rules), "form_cells": count,
              "numeric_form_cells": quantified, "currency_checks": currency_checks,
              "pdf_cells": pdf_count, "failures": failures}
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print({k: (len(v) if k == "failures" else v) for k, v in result.items()})
    for result in failures[:20]:
        print(result)
    return int(bool(failures))


if __name__ == "__main__":
    raise SystemExit(main())
