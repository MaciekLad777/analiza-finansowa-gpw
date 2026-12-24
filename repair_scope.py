"""Re-read already downloaded current GPW reports with explicit scope-heading rules."""
from __future__ import annotations
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from functools import partial
from pathlib import Path
import sqlite3

from common import connect,utc_now
from financial import ingest_one,store_result

def score(rows):
    groups=defaultdict(set)
    unknown=0
    for sheet,row,col,label,metric,kind,scope,role,currency,raw in rows:
        if role!="current" or metric is None or raw is None:continue
        if scope not in ("consolidated","standalone"):
            unknown+=1
        groups[(sheet,metric,scope,currency)].add(raw)
    return unknown,sum(len(v)>1 for v in groups.values()),len(groups)

def footprint(rows):
    return {(r[0],r[1],r[2],r[3],r[9]) for r in rows if r[9] is not None}

def run(workers=3):
    with connect() as db:
        db.execute("""CREATE TABLE IF NOT EXISTS scope_repair_log(
            filing_id TEXT PRIMARY KEY, result TEXT, before_unknown INTEGER, after_unknown INTEGER,
            before_conflicts INTEGER, after_conflicts INTEGER, checked_at TEXT, reason TEXT)""")
        db.row_factory=sqlite3.Row
        reports=[dict(r) for r in db.execute("""SELECT f.* FROM filings f WHERE f.source='GPW' AND f.status='ok'
            AND f.fiscal_year>=2024 AND NOT EXISTS(SELECT 1 FROM scope_repair_log l WHERE l.filing_id=f.id)
            AND EXISTS(SELECT 1 FROM facts x WHERE x.filing_id=f.id AND x.role='current' AND x.metric='revenue'
            AND (f.scope IS NULL OR EXISTS (SELECT 1 FROM facts y WHERE y.filing_id=f.id AND y.scope=x.scope
                AND y.role=x.role AND y.metric=x.metric AND y.currency=x.currency AND y.value_base<>x.value_base)))
            ORDER BY f.publication_date DESC""")]
    print("Ponowny odczyt zakresu:",len(reports),flush=True)
    cache=Path(__file__).resolve().parents[2]/"work"/"gpw-audit"/"details"
    totals=defaultdict(int)
    with ThreadPoolExecutor(max_workers=workers) as pool,connect() as db:
        for i,result in enumerate(pool.map(partial(ingest_one,audit_cache=cache),reports),1):
            f,status,error,digest,new,*_=result
            old=list(db.execute("SELECT sheet,row_no,column_no,label,metric,metric_kind,scope,role,currency,numeric_value FROM facts WHERE filing_id=?",(f["id"],)))
            new_rows=[(x[1],x[2],x[3],x[4],x[5],x[6],x[7],x[8],x[9],x[12]) for x in new]
            a,b=score(old),score(new_rows)
            accepted=status=="ok" and footprint(old)==footprint(new_rows) and b[0]<=a[0] and b[1]<=a[1] and b[:2]!=a[:2]
            reason="zgodne wartości źródłowe, poprawiony zakres" if accepted else "brak bezpiecznej poprawy" if status=="ok" else error
            with db:
                if accepted:store_result(db,result)
                db.execute("INSERT OR REPLACE INTO scope_repair_log VALUES(?,?,?,?,?,?,?,?)",(f["id"],"accepted" if accepted else "skipped",a[0],b[0],a[1],b[1],utc_now(),reason))
            totals["accepted" if accepted else "skipped"]+=1
            if i%100==0 or i==len(reports):print(i,len(reports),dict(totals),flush=True)

if __name__=="__main__":run()
