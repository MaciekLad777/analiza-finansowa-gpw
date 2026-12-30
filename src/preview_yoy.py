"""Recompute the affected issuer subset before committing full archive normalization."""
import argparse
import json
import sqlite3
from pathlib import Path

from common import DB, ROOT
from financial import apply_verified_unit_overrides
from pipeline import materialize_export_views
from analytics import export_analytics


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--scratch", type=Path, required=True)
    args = parser.parse_args()
    target = args.scratch
    target.mkdir(parents=True, exist_ok=True)
    snapshot = target / "preview.sqlite3"
    if snapshot.exists():
        raise FileExistsError(snapshot)
    flags = json.loads((ROOT / "docs/weryfikacja-dynamiki/sygnaly-przed.json").read_text(encoding="utf-8"))
    issuers = sorted({f["key"][0] for f in flags})
    db = sqlite3.connect(snapshot, uri=True)
    db.execute("PRAGMA journal_mode=OFF")
    db.execute("PRAGMA synchronous=OFF")
    db.execute("PRAGMA cache_size=-262144")
    db.execute("ATTACH DATABASE ? AS source_db", (f"file:{DB.as_posix()}?mode=ro",))
    fields = ("companies", "filings", "facts", "xbrl_facts", "filing_context", "pdf_statement_rows", "quotes", "valuation_quotes")
    definitions = dict(db.execute("SELECT name,sql FROM source_db.sqlite_master WHERE type='table'"))
    for name in fields:
        if name in definitions:
            db.execute(definitions[name])
    marks = ",".join("?" for _ in issuers)
    for name in ("companies", "filings", "quotes", "valuation_quotes"):
        if name not in definitions:
            continue
        db.execute(f"INSERT INTO {name} SELECT * FROM source_db.{name} WHERE isin IN ({marks})", issuers)
        print(name, db.execute(f"SELECT COUNT(*) FROM {name}").fetchone()[0], flush=True)
    for name in ("facts", "xbrl_facts", "filing_context", "pdf_statement_rows"):
        db.execute(f"INSERT INTO {name} SELECT x.* FROM main.filings f CROSS JOIN source_db.{name} x ON x.filing_id=f.id")
        print(name, db.execute(f"SELECT COUNT(*) FROM {name}").fetchone()[0], flush=True)
    db.commit()
    db.execute("DETACH DATABASE source_db")
    db.execute("CREATE INDEX facts_metric ON facts(metric,filing_id)")
    db.execute("CREATE INDEX filings_company ON filings(isin,publication_date)")
    db.executescript((ROOT / "src/views.sql").read_text(encoding="utf-8"))
    with db:
        apply_verified_unit_overrides(db)
    materialize_export_views(db)
    export_analytics(db, target)
    db.close()


if __name__ == "__main__":
    main()
