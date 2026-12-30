from __future__ import annotations

import json
import os
import sqlite3
import ssl
import threading
import time
from pathlib import Path

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
DB = DATA / "gpw.sqlite3"
SEED = ROOT / "seed"
GPW = "https://www.gpw.pl"
OAM = "https://moam.knf.gov.pl"
_local = threading.local()


def ca_bundle() -> str | bool:
    configured = os.environ.get("REQUESTS_CA_BUNDLE")
    if configured:
        return configured
    if os.name == "nt" and hasattr(ssl, "enum_certificates"):
        DATA.mkdir(exist_ok=True)
        path = DATA / "windows-ca.pem"
        if not path.exists():
            certificates = []
            for store in ("ROOT", "CA"):
                for certificate, encoding, _ in ssl.enum_certificates(store):
                    if encoding == "x509_asn":
                        certificates.append(ssl.DER_cert_to_PEM_cert(certificate))
            path.write_text("".join(certificates), encoding="ascii")
        return str(path)
    return True


def session() -> requests.Session:
    if not hasattr(_local, "session"):
        s = requests.Session()
        s.verify = ca_bundle()
        s.headers["User-Agent"] = "GPW-financial-research/1.0 (personal financial analysis)"
        retry = Retry(total=3, backoff_factor=1, status_forcelist=(429, 500, 502, 503, 504),
                      allowed_methods=("GET",), respect_retry_after_header=True)
        s.mount("https://", HTTPAdapter(max_retries=retry, pool_maxsize=8))
        _local.session = s
    return _local.session


def fetch(url, **kwargs):
    response = session().get(url, timeout=kwargs.pop("timeout", (10, 70)), **kwargs)
    response.raise_for_status()
    return response


def connect() -> sqlite3.Connection:
    DATA.mkdir(exist_ok=True)
    db = sqlite3.connect(DB, timeout=60)
    db.execute("PRAGMA journal_mode=WAL")
    db.execute("PRAGMA busy_timeout=60000")
    # Bound page cache to 128 MiB to avoid repeated disk reads during archive analytics.
    db.execute("PRAGMA cache_size=-131072")
    db.execute("PRAGMA foreign_keys=ON")
    return db


def init_db():
    with connect() as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS companies (
            isin TEXT PRIMARY KEY, symbol TEXT NOT NULL, name TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS quotes (
            isin TEXT NOT NULL REFERENCES companies(isin), date TEXT NOT NULL,
            open REAL, high REAL, low REAL, close REAL, volume INTEGER,
            source TEXT NOT NULL, currency TEXT, quality TEXT NOT NULL,
            PRIMARY KEY (isin,date)
        ) WITHOUT ROWID;
        CREATE INDEX IF NOT EXISTS quotes_date ON quotes(date);
        CREATE TABLE IF NOT EXISTS quote_status (
            isin TEXT PRIMARY KEY, status TEXT, error TEXT, checked_at TEXT,
            count INTEGER, first_date TEXT, last_date TEXT
        );
        CREATE TABLE IF NOT EXISTS filings (
            id TEXT PRIMARY KEY, isin TEXT NOT NULL REFERENCES companies(isin),
            source TEXT NOT NULL, publication_date TEXT, report_type TEXT,
            title TEXT, url TEXT NOT NULL, package_url TEXT,
            status TEXT NOT NULL DEFAULT 'pending', attempts INTEGER NOT NULL DEFAULT 0,
            error TEXT, checked_at TEXT, content_sha256 TEXT,
            fiscal_year INTEGER, fiscal_quarter INTEGER, period_start TEXT,
            period_end TEXT, scope TEXT, currency TEXT, unit_multiplier INTEGER,
            fact_count INTEGER DEFAULT 0, xbrl_count INTEGER DEFAULT 0,
            pdf_count INTEGER DEFAULT 0
        );
        CREATE INDEX IF NOT EXISTS filings_work ON filings(source,status,publication_date);
        CREATE INDEX IF NOT EXISTS filings_company ON filings(isin,publication_date);
        CREATE TABLE IF NOT EXISTS facts (
            filing_id TEXT NOT NULL REFERENCES filings(id), sheet TEXT NOT NULL,
            row_no INTEGER NOT NULL, column_no INTEGER NOT NULL,
            label TEXT NOT NULL, metric TEXT, metric_kind TEXT, scope TEXT,
            role TEXT, currency TEXT, unit_multiplier INTEGER,
            raw_value TEXT NOT NULL, numeric_value REAL, value_base REAL,
            PRIMARY KEY (filing_id,sheet,row_no,column_no)
        ) WITHOUT ROWID;
        CREATE INDEX IF NOT EXISTS facts_metric ON facts(metric,filing_id);
        CREATE TABLE IF NOT EXISTS xbrl_facts (
            filing_id TEXT NOT NULL REFERENCES filings(id), document TEXT NOT NULL,
            ordinal INTEGER NOT NULL, concept TEXT, context_id TEXT, context_start TEXT,
            context_end TEXT, dimensions TEXT, unit_ref TEXT, unit_name TEXT,
            raw_value TEXT, numeric_value REAL, scale INTEGER, format TEXT, decimals TEXT,
            PRIMARY KEY(filing_id,document,ordinal)
        ) WITHOUT ROWID;
        CREATE TABLE IF NOT EXISTS discovery (
            query TEXT PRIMARY KEY, next_page INTEGER NOT NULL DEFAULT 1,
            status TEXT NOT NULL DEFAULT 'pending', error TEXT,
            checked_at TEXT, records_found INTEGER DEFAULT 0
        );
        CREATE TABLE IF NOT EXISTS filing_context (
            filing_id TEXT PRIMARY KEY REFERENCES filings(id),
            title_context TEXT, table_context TEXT
        );
        CREATE TABLE IF NOT EXISTS pdf_statement_rows (
            filing_id TEXT NOT NULL REFERENCES filings(id), document TEXT NOT NULL,
            page INTEGER NOT NULL, statement TEXT NOT NULL, row_no INTEGER NOT NULL,
            column_no INTEGER NOT NULL, label TEXT NOT NULL, metric TEXT,
            raw_value TEXT NOT NULL, numeric_value REAL, header TEXT,
            PRIMARY KEY(filing_id,document,page,row_no,column_no)
        ) WITHOUT ROWID;
        CREATE TABLE IF NOT EXISTS pdf_status (
            filing_id TEXT PRIMARY KEY, status TEXT, error TEXT, checked_at TEXT,
            row_count INTEGER DEFAULT 0
        );
        """)
        companies = json.loads((SEED / "companies.json").read_text(encoding="utf-8"))
        db.executemany("INSERT OR IGNORE INTO companies VALUES (?,?,?)",
                       [(i, v["symbol"], v["name"]) for i,v in companies.items()])


def utc_now():
    from datetime import datetime, timezone
    return datetime.now(timezone.utc).isoformat(timespec="seconds")
