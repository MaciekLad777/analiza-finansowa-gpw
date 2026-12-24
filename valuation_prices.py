"""Unadjusted official closing prices for annual-publication valuation dates."""
from __future__ import annotations
from concurrent.futures import ThreadPoolExecutor
from datetime import date
import xlrd
from common import GPW,connect,fetch,utc_now
from prices import positive

def setup(db):
    db.executescript("""
    CREATE TABLE IF NOT EXISTS valuation_quotes (
      isin TEXT NOT NULL, date TEXT NOT NULL, close REAL NOT NULL, currency TEXT NOT NULL,
      source_url TEXT NOT NULL, PRIMARY KEY(isin,date));
    CREATE TABLE IF NOT EXISTS valuation_dates (
      date TEXT PRIMARY KEY, status TEXT NOT NULL, checked_at TEXT, error TEXT);
    """)

def get_date(dt,ids):
    url=GPW+"/archiwum-notowan"
    try:
        res=fetch(url,params={"fetch":1,"type":10,"instrument":"","date":dt})
        if not res.content.startswith(bytes.fromhex("D0CF11E0")):
            return dt,[],"no_xls","Brak odpowiedzi XLS"
        sheet=xlrd.open_workbook(file_contents=res.content).sheet_by_index(0)
        cols={str(h).strip():i for i,h in enumerate(sheet.row_values(0))}
        for name in ("ISIN","Data","Kurs zamknięcia","Waluta"):
            if name not in cols:raise ValueError("Brak kolumny "+name)
        rows=[]
        for n in range(1,sheet.nrows):
            line=sheet.row_values(n)
            i=str(line[cols["ISIN"]]).strip()
            if i not in ids or str(line[cols["Data"]])!=dt:continue
            close=positive(line[cols["Kurs zamknięcia"]])
            currency=str(line[cols["Waluta"]]).strip()
            if close and currency:rows.append((i,dt,close,currency,res.url))
        return dt,rows,"ok",None
    except Exception as exc:
        return dt,[],"error",str(exc)

def backfill(workers=4,limit=None):
    with connect() as db:
        setup(db)
        ids={x[0] for x in db.execute("SELECT isin FROM companies")}
        dates=[x[0] for x in db.execute("""
        WITH target AS (
          SELECT DISTINCT f.isin,f.publication_date
          FROM filings f
          WHERE f.status='ok' AND f.fiscal_quarter=4
            AND EXISTS (
              SELECT 1 FROM facts x WHERE x.filing_id=f.id AND x.role='current'
              AND x.metric IN ('eps','book_value_per_share') AND x.currency='PLN' AND x.value_base IS NOT NULL
            )
        ), sessions AS (
          SELECT DISTINCT (SELECT q.date FROM quotes q WHERE q.isin=t.isin AND q.date>t.publication_date
                     AND q.close>0 ORDER BY q.date LIMIT 1) dt FROM target t
        )
        SELECT s.dt FROM sessions s LEFT JOIN valuation_dates v ON v.date=s.dt
        WHERE s.dt IS NOT NULL AND (v.status IS NULL OR v.status='error') ORDER BY s.dt DESC
        """)]
    if limit:dates=dates[:limit]
    print(f"Oficjalne kursy do wyceny: {len(dates)} dni sesyjnych",flush=True)
    with ThreadPoolExecutor(max_workers=workers) as pool,connect() as db:
        for i,(dt,rows,status,error) in enumerate(pool.map(lambda dt:get_date(dt,ids),dates),1):
            with db:
                db.executemany("INSERT OR REPLACE INTO valuation_quotes VALUES(?,?,?,?,?)",rows)
                db.execute("INSERT OR REPLACE INTO valuation_dates VALUES(?,?,?,?)",(dt,status,utc_now(),error))
            if i%50==0 or i==len(dates):print(f"Wycena: {i}/{len(dates)}; ostatni {dt}, {status}, {len(rows)}",flush=True)

if __name__=="__main__":
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument("--workers",type=int,default=4)
    parser.add_argument("--limit",type=int)
    args=parser.parse_args();backfill(args.workers,args.limit)
