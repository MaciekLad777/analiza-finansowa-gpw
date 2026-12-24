from __future__ import annotations

import json
import re
from collections import defaultdict
from datetime import date, datetime, timedelta
from urllib.parse import urlparse, parse_qs

from lxml import html

from common import GPW,OAM,SEED,connect,fetch,init_db,utc_now
from financial import legal_name, oam_row, init_filing_catalog


INSERT = """INSERT OR IGNORE INTO filings(id,isin,source,publication_date,report_type,title,url,package_url)
            VALUES(?,?,?,?,?,?,?,?)"""


def issuer_names():
    with connect() as db:
        companies=db.execute("SELECT isin,symbol,name FROM companies").fetchall()
    lookup=defaultdict(set)
    for isin,symbol,name in companies:
        for alias in (symbol,name):lookup[legal_name(alias)].add(isin)
    for r in json.loads((SEED/"espi-index.json").read_text(encoding="utf-8")):
        tail=r["title"].split(" | ESPI",1)
        if len(tail)>1:
            name=tail[1].split("("+r["isin"]+")")[0]
            name=re.sub(r"^\s*\|?\s*(?:\d*/\d*)?\s*","",name).strip()
            if name and len(name)<130:lookup[legal_name(name)].add(r["isin"])
    return {name:next(iter(ids)) for name,ids in lookup.items() if len(ids)==1}


def refresh_gpw(since=None):
    init_filing_catalog()
    since=since or (date.today()-timedelta(days=21)).isoformat()
    with connect() as db:
        ids={r[0] for r in db.execute("SELECT isin FROM companies")}
    offset=0;added=0
    while True:
        params={"start":"ajaxSearch","format":"html","lang":"PL","limit":500,"letter":"",
                "action":"GPWEspiReportUnion","page":"komunikaty","categoryRaports[]":"ESPI",
                "typeRaports[]":["P","Q","R","O"],"offset":offset}
        res=fetch(GPW+"/ajaxindex.php",params=params)
        tree=html.fromstring(res.content or b"<html/>")
        rows=[];dates=[]
        for li in tree.xpath('//li[.//span[contains(@class,"date")]]'):
            ds=li.xpath('.//span[contains(@class,"date")]/text()'); aa=li.xpath('.//strong[contains(@class,"name")]//a')
            if not ds or not aa:continue
            parts=[x.strip() for x in ds[0].split("|")]
            try: dt=datetime.strptime(parts[0][:10],"%d-%m-%Y").date().isoformat()
            except ValueError:continue
            dates.append(dt)
            a=aa[0];href=a.get("href","");m=re.search(r"\(([A-Z0-9]{12})\)$",a.text_content().strip());fid=re.search(r"geru_id=(\d+)",href)
            if not m or m[1] not in ids or not fid or dt<since:continue
            rows.append(("GPW:"+fid[1],m[1],"GPW",dt,parts[1]," ".join(li.text_content().split()),GPW+"/"+href,None))
        if offset == 0 and not dates:
            raise ValueError("Nie rozpoznano katalogu komunikatów GPW")
        with connect() as db:
            before=db.total_changes;db.executemany(INSERT,rows);added+=db.total_changes-before
        if not dates or min(dates)<since or len(dates)<500:break
        offset+=500
    print(f"GPW: dodano {added} raportów od {since}",flush=True)
    return added


def oam_search_page(term,start,field="all"):
    res=fetch(OAM+"/moam.nsf/search?OpenNavigator",params={"Field":field,"Value":term,"start":start,"count":20})
    tree=html.fromstring(res.content)
    text=" ".join(tree.text_content().split())
    total_match=re.search(r"Znaleziono\s+(\d+)\s+dokument",text)
    if not total_match and "Nie znaleziono" not in text: raise ValueError("Nie rozpoznano strony wyszukiwania OAM")
    total=int(total_match[1]) if total_match else 0
    rows=[]
    for tr in tree.xpath("//table//tr"):
        cs=tr.xpath("./td")
        if len(cs)<4:continue
        nm,dt,title=[" ".join(c.text_content().split()) for c in cs[:3]]
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}",dt):continue
        links=cs[2].xpath(".//a/@href");packages=cs[3].xpath(".//a/@href")
        if not links or not packages:continue
        rows.append({"name":nm,"date":dt,"type":title.split(",")[0].strip(),"link":links[0],"package":packages[0],"title":title})
    return rows,total


def discover_oam(terms=("SRR","RR","QSr","PSr"),since=None,history=False,max_pages=None,*,strict=False):
    """Use the OAM public search and record explicitly when the 5,000-result cap is reached."""
    init_filing_catalog();lookup=issuer_names()
    since=since or ("2007-01-01" if history else (date.today()-timedelta(days=30)).isoformat())
    for term in terms:
        key=f"oam:{term}:{since}"
        with connect() as db:
            previous=db.execute("SELECT next_page,status FROM discovery WHERE query=?",(key,)).fetchone()
        start=previous[0] if history and previous and previous[1] not in ("done","capped") else 1
        if history and previous and previous[1] in ("done","capped"):continue
        found=pages=0
        while True:
            try: rows,total=oam_search_page(term,start)
            except Exception as exc:
                with connect() as db: db.execute("INSERT OR REPLACE INTO discovery VALUES(?,?,?,?,?,?)",(key,start,"error",str(exc),utc_now(),found))
                print(f"OAM {term}: {exc}",flush=True)
                if strict: raise
                break
            items=[]
            for r in rows:
                isin=lookup.get(legal_name(r["name"]))
                if isin and r["date"]>=since and r["type"].upper()==term.upper():
                    r["isin"]=isin;items.append(oam_row(r))
            found+=len(items);pages+=1
            beyond=not rows or min(r["date"] for r in rows)<since or start+20>total
            status=("capped" if beyond and total>=5000 and rows and min(r["date"] for r in rows)>=since
                    else "done" if beyond else "pending")
            with connect() as db:
                db.executemany(INSERT,items)
                db.execute("INSERT OR REPLACE INTO discovery VALUES(?,?,?,?,?,?)",(key,start+20,status,None,utc_now(),found))
            if pages%10==0 or beyond:print(f"OAM {term}: strony {pages}, dopasowania {found}, stan {status}",flush=True)
            if beyond or (max_pages and pages>=max_pages):break
            start+=20


def discover_issuer(terms=("QSr","PSr","Q","P","SRR","RR"),companies=None,max_queries=None):
    """Search individual issuers to go beyond the global OAM result cap. Results remain source-specific."""
    init_filing_catalog();lookup=issuer_names()
    with connect() as db:
        universe=db.execute("SELECT isin,symbol,name FROM companies ORDER BY isin").fetchall()
    aliases=defaultdict(set)
    for r in json.loads((SEED/"espi-index.json").read_text(encoding="utf-8")):
        tail=r["title"].split(" | ESPI",1)
        if len(tail)>1:
            a=tail[1].split("("+r["isin"]+")")[0]
            a=re.sub(r"^\s*\|?\s*(?:\d*/\d*)?\s*","",a).strip()
            if a and len(a)<130:aliases[r["isin"]].add(a)
    total_queries=0
    searches=[]
    for isin,symbol,name in universe:
        if companies and symbol not in companies and isin not in companies:continue
        variants={legal_name(a):a for a in sorted(aliases[isin]|{name}) if legal_name(a)}
        for alias in variants.values():
            name=re.sub(r"\bSPÓŁKA AKCYJNA\b|\bS\.?A\.?\b|\bSE\b","",alias,flags=re.I).strip()
            if name:searches.append((isin,symbol,name))
    for isin,symbol,name in searches:
        # OAM supports report-type AND issuer textual search. Full matching is performed by legal name.
        for typ in terms:
            key=f"issuer:{isin}:{typ}:{legal_name(name)}"
            with connect() as db:state=db.execute("SELECT next_page,status FROM discovery WHERE query=?",(key,)).fetchone()
            if state and state[1] in ("done","capped"):continue
            term=f"{typ} AND {name}"
            start=state[0] if state else 1;found=0
            while True:
                try:rows,total=oam_search_page(term,start)
                except Exception as exc:
                    with connect() as db:db.execute("INSERT OR REPLACE INTO discovery VALUES(?,?,?,?,?,?)",(key,start,"error",str(exc),utc_now(),found))
                    break
                items=[]
                for r in rows:
                    if lookup.get(legal_name(r["name"]))==isin and r["type"].upper()==typ.upper():
                        r["isin"]=isin;items.append(oam_row(r))
                found+=len(items)
                stop=not rows or start+20>total
                status="capped" if stop and total>=5000 else "done" if stop else "pending"
                with connect() as db:
                    db.executemany(INSERT,items)
                    db.execute("INSERT OR REPLACE INTO discovery VALUES(?,?,?,?,?,?)",(key,start+20,status,None,utc_now(),found))
                if stop:break
                start+=20
            total_queries+=1
            if total_queries%25==0:print(f"Wyszukiwanie emitentów OAM: {total_queries}",flush=True)
            if max_queries and total_queries>=max_queries:return
