"""Resolve every original year-over-year screen against a corrected export."""

import argparse
import csv
import json
from collections import Counter, defaultdict
from pathlib import Path

from common import ROOT

AUDIT_DIR = ROOT / "docs" / "weryfikacja-dynamiki"
KEY_FIELDS = ("isin", "scope", "currency", "perspective", "fiscal_quarter")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--analytics", type=Path, default=ROOT / "data/export/analiza_finansowa.csv")
    parser.add_argument("--flags", type=Path, default=AUDIT_DIR / "sygnaly-po-korekcie.json")
    parser.add_argument("--output", type=Path, default=AUDIT_DIR / "rozstrzygniecia.json")
    args = parser.parse_args()
    original = json.loads((AUDIT_DIR / "sygnaly-z-powiazaniem.json").read_text(encoding="utf-8"))
    post = json.loads(args.flags.read_text(encoding="utf-8"))
    post_keys = {(tuple(flag[0]), flag[1], flag[2], flag[3]) for flag in post}
    original_keys = {(tuple(flag["key"]), flag["from"], flag["to"], flag["direction"]) for flag in original}
    rules = {row["filing_id"]: row for row in json.loads((AUDIT_DIR / "rejestr-formularzy.json").read_text(encoding="utf-8"))}
    pdf_rules = set(json.loads((AUDIT_DIR / "reguly-pdf.json").read_text(encoding="utf-8")))
    indexed = {}
    fallback = defaultdict(list)
    with args.analytics.open(encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream, delimiter=";"):
            indexed[(tuple(row[field] for field in KEY_FIELDS), row["period_end"])] = row
            fallback[(row["isin"], row["perspective"], row["period_end"])].append(row)
    results = []
    for flag in original:
        key = tuple(flag["key"])
        status = (key, flag["from"], flag["to"], flag["direction"]) in post_keys
        source_ids = {source for metric in flag["metrics"] for side in ("sources_a", "sources_b") for source in metric[side]}
        corrections = sorted(source_ids & (rules.keys() | pdf_rules))
        rows = []
        for dt in (flag["from"], flag["to"]):
            row = indexed.get((key, dt))
            if row is None:
                alternatives = fallback[(key[0], key[3], dt)]
                row = alternatives[0] if len(alternatives) == 1 else None
            rows.append(row)
        if flag["nr"] in (17, 194) and status:
            resolution = "potwierdzona_zmiana_sprawozdawcza"
        elif not status and corrections:
            resolution = "blad_potwierdzony_i_skorygowany"
        else:
            resolution = "wymaga_weryfikacji"
        metrics = []
        for item in flag["metrics"]:
            before, after = rows
            metrics.append({**item, "po_a": float(before[item["metric"]]) if before and before[item["metric"]] else None,
                            "po_b": float(after[item["metric"]]) if after and after[item["metric"]] else None})
        results.append({"nr": flag["nr"], "key": flag["key"], "from": flag["from"], "to": flag["to"],
                        "direction": flag["direction"], "resolution": resolution,
                        "flag_after": status, "sources": sorted(source_ids), "corrected_sources": corrections,
                        "context_a_after": rows[0]["period_id"] if rows[0] else None,
                        "context_b_after": rows[1]["period_id"] if rows[1] else None,
                        "metrics": metrics})
    new = [flag for flag in post if (tuple(flag[0]), flag[1], flag[2], flag[3]) not in original_keys]
    result = {"original": len(original), "after": len(post), "resolutions": dict(Counter(row["resolution"] for row in results)),
              "new_flags": new, "results": results}
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    fields = ["nr", "key", "from", "to", "direction", "resolution", "flag_after", "sources", "corrected_sources",
              "context_a_after", "context_b_after", "metrics"]
    with args.output.with_suffix(".csv").open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, delimiter=";")
        writer.writeheader()
        for row in results:
            writer.writerow({**row, "key": "|".join(row["key"]), "sources": "|".join(row["sources"]),
                            "corrected_sources": "|".join(row["corrected_sources"]), "metrics": json.dumps(row["metrics"], ensure_ascii=False)})
    print({"original": len(original), "after": len(post), "resolutions": result["resolutions"], "new": len(new)})
    return int(bool(result["resolutions"].get("wymaga_weryfikacji")))


if __name__ == "__main__":
    raise SystemExit(main())
