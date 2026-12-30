"""Recover raw statement rows from older GPW PDF-only periodic reports."""
from __future__ import annotations
from concurrent.futures import ProcessPoolExecutor,as_completed
from urllib.parse import urljoin
from lxml import html
from common import connect,fetch,utc_now
from financial import normalized
from pdf_extract import extract_pdf

def recover(f):
    try:
        page=fetch(f["url"]).content
        doc=html.fromstring(page)
        attachments={}
        for a in doc.xpath('//a[starts-with(@href,"attachment/")]'):
            href=a.get("href");name=" ".join(a.text_content().split());key=normalized(name)
            if ".pdf" not in key:continue
            if any(x in key for x in ("angielski","english","_eng","_en.pdf","opinia bieglego","raport z badania","oswiadczenie")):continue
            attachments[href]=name
        # The inventory is already restricted to periodic publications. Prefer financial
        # statements and the Polish language, but retain other PDF candidates for detection.
        ordered=sorted(attachments,key=lambda h:not any(x in normalized(attachments[h]) for x in ("sprawozd","raport","qs","qsr","bilans","sf")))
        rows=[]
        for href in ordered[:4]:
            url=urljoin(f["url"],href)
            raw=fetch(url,timeout=(10,90)).content
            if b"Request Rejected" in raw[:10000]:
                return f["id"],[],"GPW odrzuciła bezpośredni adres załącznika PDF"
            if not raw.startswith(b"%PDF"):continue
            parsed=extract_pdf(f["id"],url,raw)
            rows.extend(parsed)
            if {"income","balance","cash_flow"}<={r[3] for r in rows}:break
        return f["id"],rows,None
    except Exception as exc:return f["id"],[],str(exc)

def run(workers=2):
    with connect() as db:
        db.row_factory=__import__("sqlite3").Row
        # Do not repeatedly hit the archive when its attachment endpoint rejects
        # direct access. Recheck one documented sample at the beginning of a future run.
        test=db.execute("SELECT id,url FROM filings WHERE id='GPW:11288'").fetchone()
        if test:
            sample=html.fromstring(fetch(test["url"]).content)
            link=next((x.get("href") for x in sample.xpath('//a[starts-with(@href,"attachment/")]') if ".pdf" in x.get("href","").lower()),None)
            if link:
                test_response=fetch(urljoin(test["url"],link))
                if b"Request Rejected" in test_response.content[:10000]:
                    print("GPW PDF: bezpośredni endpoint odrzuca dostęp – pominięto dalsze próby.",flush=True)
                    return
        targets=[dict(r) for r in db.execute("""SELECT f.id,f.url FROM filings f LEFT JOIN pdf_status p ON f.id=p.filing_id
            WHERE f.source='GPW' AND f.status='no_numeric_data' AND f.pdf_count>0
              AND (p.filing_id IS NULL OR p.status IN ('error','unverified_access'))
              ORDER BY f.publication_date""")]
    print(f"Starsze raporty GPW PDF: {len(targets)}",flush=True)
    with ProcessPoolExecutor(max_workers=workers) as pool,connect() as db:
        done=0
        for offset in range(0,len(targets),workers*4):
            for future in as_completed([pool.submit(recover,x) for x in targets[offset:offset+workers*4]]):
                fid,rows,error=future.result()
                with db:
                    if not error:
                        db.execute("DELETE FROM pdf_statement_rows WHERE filing_id=?",(fid,))
                        db.executemany("INSERT OR REPLACE INTO pdf_statement_rows VALUES(?,?,?,?,?,?,?,?,?,?,?)",rows)
                    db.execute("INSERT OR REPLACE INTO pdf_status VALUES(?,?,?,?,?)",
                           (fid,"error" if error else "raw_pdf" if rows else "no_tables",error,utc_now(),len(rows)))
                done+=1
                if done%50==0 or done==len(targets):print(f"Starsze PDF GPW: {done}/{len(targets)}",flush=True)

if __name__=="__main__":run()
