"""Conservative extraction of detailed statement rows from temporary OAM PDFs.

PDF layouts are issuer-specific; no inferred column is promoted to a canonical value.
Rows and headers remain available for a validated mapping, without storing the PDF.
"""
from __future__ import annotations

import io
import re
import zipfile
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor

from pypdf import PdfReader

from common import connect,fetch,init_db,utc_now
from financial import metric,normalized,number,pdf_number,unpack


STATEMENTS=[
 ("income",re.compile(r"(?:skonsolidowane\s+)?(?:sprawozdanie z (?:wyniku|zyskow|cal[kł]owitych dochodow|dochodu)|rachunek zyskow i strat)")),
 ("balance",re.compile(r"sprawozdanie z sytuacji finansowej|\bbilans\b")),
 ("cash_flow",re.compile(r"(?:sprawozdanie|rachunek) z przeplywow pienieznych")),
 ("equity_changes",re.compile(r"(?:sprawozdanie|zestawienie) (?:ze|z) zmian w kapitale wlasnym")),
]


def _parse_pages(filing_id,document,pages,engine):
    result=[]; active=None; headers=[]; pages_without_rows=0; section_scope=None
    for index,text in enumerate(pages):
        lines=text.splitlines()
        if not any(ch.isdigit() for ch in text):continue
        fresh=None
        for line in lines[:20]:
            stripped=normalized(line)
            if len(stripped)>150 or "spis tresci" in stripped or re.search(r"\.{3,}",stripped):continue
            for kind,pattern in STATEMENTS:
                if pattern.search(stripped):fresh=kind;break
            if fresh:
                # The actual statement heading is stronger scope evidence than the filename.
                section_scope="consolidated" if "skonsolidowan" in stripped else "standalone" if "jednostkow" in stripped else None
                break
        if fresh:active=fresh;headers=[];pages_without_rows=0
        elif any(re.search(r"\bnoty\b|informacje obja[sś]niajace|informacje ogolne",normalized(line)) for line in lines[:8]):
            active=None;headers=[];section_scope=None
        if not active:continue
        found=0
        for row_no,line in enumerate(lines):
            if re.search(r"\b(?:20\d\d[-.]\d{1,2}[-.]\d{1,2}|\d{1,2}[-.]\d{1,2}[-.]20\d\d)\b",line):
                headers.append(line.strip()[:400]);headers=headers[-4:]
            parts=[x.strip() for x in re.split(r"\s{2,}",line.strip()) if x.strip()]
            if len(parts)<2 or not re.search(r"[A-Za-ząćęłńóśźż]",parts[0]):continue
            if len(parts[0])>250 or len(parts[0])<3:continue
            vals = [(n, v, pdf_number(filing_id, v) if active in ('balance','cash_flow') else number(v))
                    for n, v in enumerate(parts[1:], 1)]
            vals = [(n, raw, value) for n, raw, value in vals if value is not None]
            if not vals:continue
            label=parts[0];code,_=metric(label)
            for col,raw,val in vals:
                result.append((filing_id,document,index+1,active,row_no,col,label,code,raw,val," | ".join(headers)+" | silnik="+engine+(" | zakres_pdf="+section_scope if section_scope else "")))
            found+=1
        pages_without_rows=0 if found else pages_without_rows+1
        if pages_without_rows>=2:active=None
    return result


def _fast_pages(data):
    import pymupdf
    from pymupdf.__main__ import page_layout
    with pymupdf.open(stream=data,filetype="pdf") as doc:
        if len(doc)<3:return []
        pages=[]
        for i in range(min(45,len(doc))):
            output=io.BytesIO()
            page_layout(doc[i],output,2,3,True,False,
                        pymupdf.TEXT_PRESERVE_LIGATURES|pymupdf.TEXT_PRESERVE_WHITESPACE)
            pages.append(output.getvalue().decode("utf-8"))
        return pages


def _slow_pages(data):
    reader=PdfReader(io.BytesIO(data))
    return [p.extract_text(extraction_mode="layout") or "" for p in reader.pages[:45]] if len(reader.pages)>=3 else []


def extract_pdf(filing_id,document,data,engine="fast"):
    # The fast engine runs in an isolated process; unrecognized layouts remain subject
    # to the same explicit date/scope/anchor validation in analytics.py.
    if engine=="fast":
        try:
            rows=_parse_pages(filing_id,document,_fast_pages(data),"pymupdf-1.28.2")
            if rows:return rows
        except Exception:
            pass
    return _parse_pages(filing_id,document,_slow_pages(data),"pypdf")


def extract_package_content(filing, b):
        rows=[]
        with zipfile.ZipFile(io.BytesIO(b)) as archive:
            for rap in [n for n in archive.namelist() if n.lower().endswith('.rap')]:
                with zipfile.ZipFile(io.BytesIO(unpack(archive.read(rap)))) as inner:
                    candidates=[]
                    for n in inner.namelist():
                        if n.startswith('Attachment/') and n.lower().endswith('.pdf'):
                            key=normalized(n)
                            if any(x in key for x in ('raport z przegladu','sprawozdanie z badania','sprawozdanie zarzadu','audit report','management report','oswiadczenie')):continue
                            candidates.append(n)
                    # Prefer the Polish full financial report; retain one document with detected statement rows.
                    candidates.sort(key=lambda n:(not any(x in normalized(n) for x in ('skonsolidowan','sprawozdanie finansowe','raport kwartalny','raport polroczny','ssf')), 'english' in normalized(n) or 'consolidated' in normalized(n)))
                    for n in candidates[:4]:
                        data=unpack(inner.read(n))
                        if not data.startswith(b'%PDF'):continue
                        extracted=extract_pdf(filing['id'],rap+':'+n,data)
                        if extracted:
                            rows.extend(extracted)
                            if {'income','balance','cash_flow'}<={x[3] for x in extracted}:break
        return rows


def extract_package(filing):
    try:
        b=fetch(filing["package_url"],timeout=(10,120)).content
        return filing['id'],extract_package_content(filing,b),None
    except Exception as exc:return filing['id'],[],str(exc)


def backfill(workers=2,limit=None):
    init_db()
    with connect() as db:
        db.row_factory=__import__('sqlite3').Row
        q="""SELECT f.id,f.package_url FROM filings f LEFT JOIN pdf_status p ON p.filing_id=f.id
             WHERE f.source='OAM' AND f.status IN ('ok','no_numeric_data') AND f.pdf_count>0 AND (p.filing_id IS NULL OR p.status='error')
             ORDER BY f.publication_date DESC"""
        if limit:q+=f" LIMIT {int(limit)}"
        todo=[dict(x) for x in db.execute(q)]
    print(f"PDF (dane tabelaryczne): {len(todo)} raportów",flush=True)
    with ProcessPoolExecutor(max_workers=workers) as pool,connect() as db:
        for i,result in enumerate(pool.map(extract_package,todo),1):
            fid,rows,error=result
            with db:
                db.executemany("INSERT OR REPLACE INTO pdf_statement_rows VALUES(?,?,?,?,?,?,?,?,?,?,?)",rows)
                db.execute("INSERT OR REPLACE INTO pdf_status VALUES(?,?,?,?,?)",(fid,"error" if error else "ok" if rows else "no_tables",error,utc_now(),len(rows)))
            if i%20==0 or i==len(todo):print(f"PDF {i}/{len(todo)}",flush=True)
