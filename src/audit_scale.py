import argparse
import collections
import csv
import itertools
import json
import math
import re
import sqlite3
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
parser = argparse.ArgumentParser(description="Kontrola skali sprawozdań finansowych")
parser.add_argument("--output", type=Path, default=ROOT / "docs" / "audyt-skali-kandydaci.json")
parser.add_argument("--changes", type=Path, default=ROOT / "docs" / "audyt-skali-zmiany.json")
parser.add_argument("--only-changes", action="store_true", help="Sprawdź wyłącznie dynamikę z aktualnego eksportu CSV")
parser.add_argument("--database", type=Path, default=ROOT / "data/gpw.sqlite3", help="Baza tylko do odczytu do przesiewu skali")
parser.add_argument("--analytics-file", type=Path, default=ROOT / "data/export/analiza_finansowa.csv", help="CSV analityczny do kontroli dynamiki")
parser.add_argument("--grouping-output", type=Path, help="Zapisz dodatkowe kandydatury formatu grupowania tysięcy")
args = parser.parse_args()
if not args.only_changes:
    C=sqlite3.connect(f"file:{args.database.resolve().as_posix()}?mode=ro", uri=True)
    C.row_factory=sqlite3.Row
    C.execute("PRAGMA cache_size=-131072")
    anchors=dict(zip("Revenue ProfitLossFromOperatingActivities ProfitLossBeforeTax ProfitLoss ProfitLossAttributableToOwnersOfParent Assets CurrentAssets NoncurrentAssets Equity Liabilities CurrentLiabilities NoncurrentLiabilities Inventories CashAndCashEquivalents CashFlowsFromUsedInOperatingActivities CashFlowsFromUsedInInvestingActivities CashFlowsFromUsedInFinancingActivities".split(),"revenue operating_income pretax_income net_income net_income_parent assets assets_current assets_noncurrent equity liabilities liabilities_current liabilities_noncurrent inventory cash operating_cash_flow investing_cash_flow financing_cash_flow".split()))
    groups=collections.defaultdict(dict)
    filings={}
    def add(key,rep,metric,value):
        if value and math.isfinite(value):
            groups[key].setdefault(rep,collections.defaultdict(set))[metric].add(value)
    q=",".join("?" for _ in anchors)
    for r in C.execute(f"""SELECT f.id,f.isin,f.fiscal_year,f.fiscal_quarter,f.period_end,f.publication_date,f.url,x.scope,x.role,x.currency,x.metric,x.value_base
    FROM filings f CROSS JOIN facts x ON f.id=x.filing_id WHERE f.status='ok' AND f.fiscal_year IS NOT NULL AND x.role IN ('current','comparison') AND x.scope IN ('standalone','consolidated') AND x.metric IN ({q}) AND x.value_base IS NOT NULL ORDER BY f.id""",tuple(anchors.values())):
        if r['role']=='comparison' and r['fiscal_quarter']!=4:continue
        year=r['fiscal_year']-(r['role']=='comparison')
        key=(r['isin'],r['scope'],year,r['fiscal_quarter'])
        rep=(r['id'],'FORM',r['role'],r['currency'])
        add(key,rep,r['metric'],r['value_base'])
        filings[r['id']]=[r['isin'],r['publication_date'],r['url']]
    print("Forms",len(groups),len(filings),flush=True)
    for r in C.execute(f"""SELECT f.id,f.isin,f.fiscal_year,f.report_type,f.period_end,f.publication_date,f.url,x.concept,x.context_end,x.context_start,x.unit_name,x.numeric_value,x.scale
    FROM filings f CROSS JOIN xbrl_facts x ON f.id=x.filing_id WHERE f.status='ok' AND f.fiscal_quarter=4 AND f.report_type IN ('SRR','RR') AND x.dimensions='[]' AND x.concept IN ({q}) AND x.unit_name IN ('iso4217:PLN','iso4217:EUR','iso4217:USD') AND x.numeric_value IS NOT NULL AND (x.context_start IS NULL OR julianday(x.context_end)-julianday(x.context_start) BETWEEN 340 AND 390) ORDER BY f.id""",tuple('ifrs-full:'+a for a in anchors)):
        if not r['context_end']:continue
        year=int(r['context_end'][:4])
        if r['period_end'] and r['context_end'][4:]!=r['period_end'][4:]:continue
        if year not in (r['fiscal_year'],r['fiscal_year']-1):continue
        key=(r['isin'],'consolidated' if r['report_type']=='SRR' else 'standalone',year,4)
        rep=(r['id'],'XBRL',r['context_end'],r['unit_name'].split(':')[-1])
        add(key,rep,anchors[r['concept'].split(':')[-1]],r['numeric_value'])
        filings[r['id']]=[r['isin'],r['publication_date'],r['url']]
    print("All",len(groups),len(filings),flush=True)
    matches=[]
    for key,reps in groups.items():
        for (a,am),(b,bm) in itertools.combinations(reps.items(),2):
            votes=collections.defaultdict(list)
            for m in am.keys()&bm.keys():
                if len(am[m])!=1 or len(bm[m])!=1:continue
                av,bv=next(iter(am[m])),next(iter(bm[m]))
                ratio=av/bv
                if ratio<=0:continue
                for power in (-6,-3,3,6):
                    if abs(ratio/10**power-1)<.025:
                        votes[power].append([m,av,bv])
            for power,metrics in votes.items():
                if len(metrics)>=3:
                    matches.append(dict(key=key,a=a,b=b,power=power,metrics=metrics))
    args.output.write_text(json.dumps(dict(groups=len(groups),filings=len(filings),companies=len({k[0] for k in groups}),matches=matches),indent=2),encoding='utf-8')
    print("Matches",len(matches),flush=True)
if args.grouping_output:
    from financial import grouped_integer, VERIFIED_FORM_GROUPING

    with sqlite3.connect(f"file:{args.database.resolve().as_posix()}?mode=ro", uri=True) as db:
        contexts = {
            filing_id: (isin, multiplier, header)
            for filing_id, isin, multiplier, header in db.execute("""
                SELECT f.id,f.isin,f.unit_multiplier,c.table_context
                FROM filings f JOIN filing_context c ON f.id=c.filing_id
                WHERE f.status='ok' AND f.source IN ('GPW','OAM')
            """)
        }
        confirmed_issuers = {
            contexts[fid][0] for fid in VERIFIED_FORM_GROUPING if fid in contexts
        }
        grouped_cells = collections.defaultdict(list)
        for fid, raw, metric in db.execute("""
            SELECT f.id,x.raw_value,x.metric FROM filings f JOIN facts x ON f.id=x.filing_id
            WHERE f.status='ok' AND f.source IN ('GPW','OAM')
              AND x.metric_kind IN ('flow','stock') AND x.role IN ('current','comparison')
              AND x.raw_value LIKE '%.%'
        """):
            if grouped_integer(raw, ".") is not None:
                grouped_cells[fid].append((metric, raw))

    grouping_evidence = []
    for fid, cells in grouped_cells.items():
        if fid in VERIFIED_FORM_GROUPING or fid not in contexts:
            continue
        isin, multiplier, header = contexts[fid]
        if multiplier not in (1000, 1000000) or not header:
            continue
        if len(cells) < 6 or len({metric for metric, _ in cells}) < 3:
            continue
        multiple_groups = bool(re.search(r"(?<![\d.])\d{1,3}(?:\.\d{3}){2,}(?![\d.])", header))
        if isin in confirmed_issuers or multiple_groups:
            grouping_evidence.append({
                "filing_id": fid, "isin": isin, "grouped_cells": len(cells),
                "explicit_multiple_groups": multiple_groups, "examples": cells[:4],
            })
    args.grouping_output.write_text(
        json.dumps(grouping_evidence, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print("New grouping candidates", len(grouping_evidence), flush=True)

# Supplement exact same-period comparisons with year-over-year screening.
# This stage flags possible anomalies and does not infer a correction.
series = collections.defaultdict(list)
anchors_for_changes = ("revenue", "operating_income", "net_income", "assets", "equity",
                       "liabilities", "liabilities_current", "assets_current", "cash",
                       "inventory", "operating_cash_flow")
with args.analytics_file.open(encoding="utf-8-sig", newline="") as stream:
    for row in csv.DictReader(stream, delimiter=";"):
        key = tuple(row[column] for column in ("isin", "scope", "currency", "perspective", "fiscal_quarter"))
        series[key].append(row)
flags = []
for key, rows in series.items():
    rows.sort(key=lambda row: row["period_end"])
    for previous, current in zip(rows, rows[1:]):
        if int(current["period_end"][:4]) - int(previous["period_end"][:4]) != 1:
            continue
        for direction in (-3, 3):
            metrics = []
            for metric in anchors_for_changes:
                try:
                    ratio = float(current[metric]) / float(previous[metric])
                except (ValueError, ZeroDivisionError):
                    continue
                if 0.3 < ratio / 10**direction < 3:
                    metrics.append(metric)
            if len(metrics) >= 3:
                flags.append([key, previous["period_end"], current["period_end"], direction, metrics])
args.changes.write_text(json.dumps(flags, indent=2, ensure_ascii=False), encoding="utf-8")
print("Series", len(series), "flags", len(flags), flush=True)
