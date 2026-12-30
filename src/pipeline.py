from __future__ import annotations

import argparse
import csv
import gzip
import json
import sqlite3
import shutil
from contextlib import closing
from tempfile import TemporaryDirectory
from pathlib import Path
from datetime import date

from common import ROOT,DATA,DB,connect,init_db
from financial import init_filing_catalog,backfill as financial_backfill,repair_normalization,apply_verified_unit_overrides
from prices import backfill as prices_backfill,refresh_daily
from discovery import refresh_gpw,discover_oam,discover_issuer


def views():
    init_db()
    with connect() as db:db.executescript((ROOT/"src/views.sql").read_text(encoding="utf-8"))


def status():
    init_filing_catalog();views()
    with connect() as db:
        print("Spółki:",db.execute("SELECT count(*) FROM companies").fetchone()[0])
        print("Notowania:",db.execute("SELECT count(*),count(DISTINCT isin),min(date),max(date) FROM quotes").fetchone())
        print("Stan notowań:",db.execute("SELECT status,count(*) FROM quote_status GROUP BY status").fetchall())
        print("Stan raportów (źródło, stan, liczba, wartości formularzy, fakty XBRL):")
        for r in db.execute("SELECT source,status,count(*),sum(fact_count),sum(xbrl_count) FROM filings GROUP BY source,status"):
            print(r)
        print("Katalog OAM:",db.execute("SELECT status,count(*) FROM discovery GROUP BY status").fetchall())
        print("Rozmiar bazy:",round(DB.stat().st_size/1024/1024,1),"MiB")


def materialize_export_views(db):
    """Reuse expensive candidate/period queries within the export read snapshot."""
    definitions = dict(db.execute("SELECT name,sql FROM sqlite_master WHERE type='view'"))
    for name in ("v_metric_candidates", "v_period_metrics"):
        # TEMP objects shadow the permanent views only for this export connection.
        # Their SELECT bodies are the same definitions installed by views.sql.
        body = definitions[name].split(" AS", 1)[1]
        db.execute(f"CREATE TEMP TABLE {name} AS {body}")
        print("Migawka", name, flush=True)
    db.execute("""CREATE INDEX temp.export_period_lookup ON v_period_metrics
                 (isin,fiscal_year,fiscal_quarter,metric,scope,currency)""")
    for name in ("v_quarter_metrics", "v_balance_checks", "v_source_conflicts"):
        body = definitions[name].split(" AS", 1)[1]
        db.execute(f"CREATE TEMP VIEW {name} AS {body}")


def export_tables(db, target):
    queries={
      "spolki.csv":"SELECT * FROM companies ORDER BY symbol",
      "notowania.csv":"SELECT * FROM quotes ORDER BY isin,date",
      "raporty.csv":"SELECT id,isin,source,publication_date,report_type,title,url,status,fiscal_year,fiscal_quarter,period_start,period_end,scope,currency,unit_multiplier,fact_count,xbrl_count FROM filings ORDER BY publication_date,isin,id",
      "metryki_okresowe.csv":"SELECT * FROM v_period_metrics ORDER BY isin,fiscal_year,fiscal_quarter,metric",
      "metryki_kwartalne.csv":"SELECT * FROM v_quarter_metrics ORDER BY isin,fiscal_year,fiscal_quarter,metric",
      "pokrycie.csv":"SELECT * FROM v_company_coverage ORDER BY symbol",
      "kontrola_bilansu.csv":"SELECT * FROM v_balance_checks ORDER BY isin,fiscal_year,fiscal_quarter",
      "rozbieznosci_zrodel.csv":"SELECT * FROM v_source_conflicts ORDER BY isin,fiscal_year,fiscal_quarter",
    }
    # One database snapshot for every export so Power BI tables remain consistent.
    with db:
        db.execute("BEGIN")
        materialize_export_views(db)
        for name,query in queries.items():
            temp=target/(name+".tmp")
            cur=db.execute(query)
            count=0
            with temp.open("w",encoding="utf-8-sig",newline="") as file:
                writer=csv.writer(file,delimiter=";")
                writer.writerow([d[0] for d in cur.description])
                for batch in iter(lambda:cur.fetchmany(10000),[]):
                    writer.writerows(batch);count+=len(batch)
            temp.replace(target/name)
            print(name,count,flush=True)
        from analytics import export_analytics
        export_analytics(db, target)
        db.commit()


def export(scratch=False, *, normalize=True):
    """Validate the complete export in a staging folder before replacing published files."""
    views()
    if normalize:
        with closing(connect()) as db, db:
            apply_verified_unit_overrides(db)
    target=DATA/"export";target.mkdir(exist_ok=True)
    with TemporaryDirectory(prefix="gpw-export-", dir=None if scratch else DATA) as directory:
        stage=Path(directory); exported=stage/"export"; exported.mkdir()
        docs=stage/"docs";docs.mkdir()
        if scratch:
            print("Kopia SQLite na dysku roboczym",flush=True)
            with closing(connect()) as source,closing(sqlite3.connect(stage/"gpw.sqlite3")) as snapshot:
                source.backup(snapshot,pages=8192)
                snapshot.execute("PRAGMA cache_size=-262144")
                print("Migawka gotowa",flush=True)
                export_tables(snapshot,exported)
        else:
            with closing(connect()) as db:
                export_tables(db,exported)
        from validate_analytics import main as validate_analytics
        validate_analytics(exported,docs)
        from audit_measures import main as audit_measures
        audit_measures(exported,docs)
        # Stage each file on the destination volume before replacing it.
        for folder,destination in ((exported,target),(docs,ROOT/"docs")):
            for path in folder.iterdir():
                temporary=destination/(path.name+".update-tmp")
                shutil.copyfile(path,temporary)
                temporary.replace(destination/path.name)
        print("Eksport zatwierdzony i zapisany",flush=True)


def snapshot(path):
    """Consistent compressed SQLite snapshot, safe while other workers are active."""
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    temp=path.with_suffix(".sqlite3.tmp")
    from contextlib import closing
    with closing(connect()) as source,closing(sqlite3.connect(temp)) as destination:
        source.backup(destination)
        destination.commit()
        if destination.execute("PRAGMA quick_check").fetchone()[0]!="ok":
            raise RuntimeError("Migawka bazy nie przeszła kontroli spójności SQLite")
    zipped=path.with_suffix(path.suffix+".tmp")
    with temp.open("rb") as inp,gzip.open(zipped,"wb",compresslevel=5) as out:shutil.copyfileobj(inp,out)
    zipped.replace(path);temp.unlink()


def update(workers=4,limit=500):
    """Daily incremental job. Backfill continues with a bounded batch if history is incomplete."""
    init_filing_catalog()
    with connect() as db:
        last_quote=db.execute("SELECT max(date) FROM quotes").fetchone()[0]
    days=max(10,(date.today()-date.fromisoformat(last_quote)).days+3) if last_quote else 10
    refresh_daily(days,strict=True)
    refresh_gpw();discover_oam(terms=("SRR","RR","QSr","PSr"),history=False,strict=True)
    # New reports have priority because the queue is ordered newest first.
    financial_backfill("GPW",workers=workers,limit=limit)
    financial_backfill("OAM",workers=min(workers,2),limit=max(20,limit//5),deep_pdf=True)
    from valuation_prices import backfill as valuation_backfill
    valuation_backfill(workers=min(workers,4))
    views();status()


def main():
    p=argparse.ArgumentParser(description="Analiza finansowa spółek GPW – pobieranie i ujednolicanie danych")
    sub=p.add_subparsers(dest="command",required=True)
    for name in ("init","status","repair"):sub.add_parser(name)
    e=sub.add_parser("export");e.add_argument("--scratch",action="store_true")
    pr=sub.add_parser("prices");pr.add_argument("--workers",type=int,default=3);pr.add_argument("--all",action="store_true")
    daily=sub.add_parser("prices-update");daily.add_argument("--days",type=int,default=10)
    b=sub.add_parser("backfill");b.add_argument("--source",choices=["GPW","OAM"],required=True);b.add_argument("--workers",type=int,default=4);b.add_argument("--limit",type=int);b.add_argument("--audit-cache");b.add_argument("--deep-pdf",action="store_true")
    g=sub.add_parser("discover-gpw");g.add_argument("--since")
    o=sub.add_parser("discover-oam");o.add_argument("--history",action="store_true");o.add_argument("--since");o.add_argument("--types",nargs="+",default=["SRR","RR","QSr","PSr"]);o.add_argument("--max-pages",type=int)
    i=sub.add_parser("discover-issuers");i.add_argument("--types",nargs="+",default=["QSr","PSr","Q","P","SRR","RR"]);i.add_argument("--companies",nargs="+");i.add_argument("--max-queries",type=int)
    pdf=sub.add_parser("pdf-details");pdf.add_argument("--workers",type=int,default=2);pdf.add_argument("--limit",type=int)
    u=sub.add_parser("update");u.add_argument("--workers",type=int,default=4);u.add_argument("--limit",type=int,default=500)
    s=sub.add_parser("snapshot");s.add_argument("path")
    a=p.parse_args()
    if a.command=="init":init_filing_catalog();views()
    elif a.command=="status":status()
    elif a.command=="export":export(a.scratch)
    elif a.command=="repair":repair_normalization()
    elif a.command=="prices":prices_backfill(a.workers,a.all)
    elif a.command=="prices-update":refresh_daily(a.days)
    elif a.command=="backfill":financial_backfill(a.source,a.workers,a.limit,a.audit_cache,deep_pdf=a.deep_pdf)
    elif a.command=="discover-gpw":refresh_gpw(a.since)
    elif a.command=="discover-oam":discover_oam(a.types,a.since,a.history,a.max_pages)
    elif a.command=="discover-issuers":discover_issuer(a.types,a.companies,a.max_queries)
    elif a.command=="pdf-details":
        from pdf_extract import backfill as pdf_backfill
        pdf_backfill(a.workers,a.limit)
    elif a.command=="update":update(a.workers,a.limit)
    elif a.command=="snapshot":snapshot(a.path)


if __name__=="__main__":main()
