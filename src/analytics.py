"""Canonical periods, deterministic reconstruction and audit exports for Power BI."""
from __future__ import annotations

import csv
import json
import re
from collections import defaultdict, Counter
from datetime import date, timedelta
from calendar import monthrange
from pathlib import Path

from financial import period_ranges, valid_date, normalized, DATE_PATTERN

FLOW = """revenue operating_income net_income net_income_parent pretax_income operating_cash_flow
investing_cash_flow financing_cash_flow ebitda depreciation capex cost_of_sales interest_expense""".split()
STOCK = """assets equity equity_parent liabilities liabilities_current liabilities_noncurrent
assets_current assets_noncurrent cash inventory trade_receivables trade_payables borrowings_current
borrowings_noncurrent lease_current lease_noncurrent""".split()
METRICS = FLOW + STOCK
XBRL = {
    "CostOfSales": "cost_of_sales", "DepreciationAndAmortisationExpense": "depreciation",
    "InterestExpense": "interest_expense", "CurrentTradeReceivables": "trade_receivables",
    "CurrentTradePayables": "trade_payables", "TradeAndOtherCurrentPayablesToTradeSuppliers": "trade_payables", "CurrentBorrowingsAndCurrentPortionOfNoncurrentBorrowings": "borrowings_current",
    "LongtermBorrowings": "borrowings_noncurrent", "CurrentLeaseLiabilities": "lease_current",
    "NoncurrentLeaseLiabilities": "lease_noncurrent", "EquityAttributableToOwnersOfParent": "equity_parent",
}
CURRENCIES = {"PLN", "EUR", "USD", "GBP", "CHF"}
PERIODS = {"quarter": "Kwartał", "ytd": "Narastająco", "fy": "Rok", "ttm": "Ostatnie 12 miesięcy"}


def parse_date(s):
    try:
        return date.fromisoformat(s)
    except (ValueError, TypeError):
        return None


def days(s, e):
    return (e - s).days + 1


def write_csv(target, filename, fields, rows):
    path = target / filename
    temp = path.with_suffix(".tmp")
    with temp.open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=fields, delimiter=";")
        writer.writeheader()
        writer.writerows(rows)
    temp.replace(path)


def export_analytics(db, target):
    """Use a single read transaction supplied by the caller."""
    db.row_factory = __import__("sqlite3").Row
    candidates = defaultdict(list)
    audit = Counter()
    filing_info = {r["id"]:r for r in db.execute(
        "SELECT f.id,f.isin,f.publication_date,f.fiscal_year,f.fiscal_quarter,f.period_start,f.period_end,f.report_type,c.title_context,c.table_context FROM filings f LEFT JOIN filing_context c ON c.filing_id=f.id WHERE f.status='ok'")}
    schedules = defaultdict(set)
    effective_q={}
    def expected_end(start, q):
        month_index = start.year*12+start.month-1+3*q-1
        year, month = divmod(month_index,12)
        return date(year,month+1,monthrange(year,month+1)[1])
    for r in filing_info.values():
        start, end = parse_date(r["period_start"]), parse_date(r["period_end"])
        q = r["fiscal_quarter"]
        if q is None and start and end and start.day==1 and "narastaj" in normalized(r["table_context"] or ""):
            options=[n for n in (1,2,3,4) if expected_end(start,n)==end]
            if len(options)==1 and r["report_type"] in ("Kwartalny","QSr","Q"):
                q=options[0]
                audit["kwartał_z_jawnego_zakresu"]+=1
        effective_q[r["id"]]=q
        if start and end and start.day==1 and q in (1,2,3,4) and expected_end(start,q)==end:
            schedules[(r["isin"],r["fiscal_year"],start)].add(q)
    verified = defaultdict(list)
    for (isin,year,start), quarters in schedules.items():
        if len(quarters)>=2:verified[(isin,year)].append(start)
    hints = defaultdict(set)
    def fiscal_period(fid, start, end):
        f=filing_info.get(fid)
        if not f:return start,end,False
        q=effective_q[fid]
        starts=verified.get((f["isin"],f["fiscal_year"]),[])
        if not start and not end and len(starts)==1 and q in (1,2,3,4):
            return starts[0],expected_end(starts[0],q),True
        return start,end,False

    def add(isin, scope, currency, metric, start, end, value, fid, publication, method, rank):
        if scope not in ("consolidated","standalone"):
            f=filing_info.get(fid)
            title=normalized(f["title_context"] or "") if f else ""
            if re.search(r"raport kwartalny (?:q|qr)\s*[1-4]\s*/",title) or re.search(r"raport (?:polroczny (?:sa-)?p|roczny (?:sa-)?r)\s*[/0-9]",title):
                scope="standalone"
                method += "+zakres_formularza_Q_P_R"
                audit["zakres_jednostkowy_z_formularza"] += 1
        if scope not in ("consolidated", "standalone") or currency not in CURRENCIES or metric not in METRICS:
            return
        if not end or value is None or (metric in FLOW and (not start or not 70 <= days(start, end) <= 390)):
            audit["nieustalony_okres"] += 1
            return
        if metric=="capex":value=abs(value)
        if metric in STOCK:
            start = None
        else:
            f=filing_info.get(fid)
            if f and effective_q.get(fid) in (1,2,3,4):
                hints[(isin,scope,currency,start,end)].add(effective_q[fid])
        candidates[(isin, scope, currency, metric, start, end)].append((rank, publication or "", fid, value, method))

    # Repair two statement blocks that the original HTML form parser assigned to
    # one scope. Require explicit group and standalone headings and a repeated
    # complete income-statement structure; never split merely on a duplicate value.
    splits={}
    for r in db.execute("""SELECT f.id,x.sheet FROM facts x NOT INDEXED CROSS JOIN filings f ON f.id=x.filing_id
                     WHERE f.status='ok' AND f.scope='consolidated' AND x.scope='consolidated'
                     AND x.role='current' AND x.metric='revenue' AND x.value_base IS NOT NULL
                     GROUP BY f.id,x.sheet HAVING count(DISTINCT x.row_no)=2 AND count(DISTINCT x.value_base)=2"""):
        info=filing_info[r["id"]]
        header=normalized(info["table_context"] or "")
        group_heading=re.search(r"(?:dane|sprawozdanie).{0,35}skonsolidowan|skonsolidowane dane",header)
        standalone_heading=re.search(r"(?:dane|sprawozdanie).{0,35}jednostkow|jednostkowe dane",header)
        if not group_heading or not standalone_heading or standalone_heading.start()<=group_heading.start():continue
        rows=list(db.execute("SELECT row_no,metric,label FROM facts WHERE filing_id=? AND sheet=? AND role='current' AND scope='consolidated' AND value_base IS NOT NULL ORDER BY row_no",(r["id"],r["sheet"])))
        sales=[x for x in rows if x["metric"]=="revenue"]
        if len(sales)!=2 or sales[1]["row_no"]-sales[0]["row_no"]<8:continue
        first,second=sales
        pre={x["metric"] for x in rows if first["row_no"]<=x["row_no"]<second["row_no"]}
        post={x["metric"] for x in rows if x["row_no"]>=second["row_no"]}
        if not {"operating_income","assets"} <= pre or not {"operating_income","assets"} <= post:continue
        splits[(r["id"],r["sheet"])]=second["row_no"]
        audit["rozdzielenie_bloków_konsolidacji"]+=1
    split_filings={i for i,_ in splits}
    for (fid,sheet),boundary in splits.items():
        info=filing_info[fid]
        start,end,inferred=fiscal_period(fid,parse_date(info["period_start"]),parse_date(info["period_end"]))
        classified=defaultdict(set)
        for x in db.execute("SELECT row_no,metric,scope,currency,value_base FROM facts WHERE filing_id=? AND sheet=? AND role='current' AND value_base IS NOT NULL",(fid,sheet)):
            scope="standalone" if x["row_no"]>=boundary else "consolidated"
            if x["metric"] not in ("capex","depreciation","cost_of_sales"):classified[(x["metric"],scope,x["currency"])].add(x["value_base"])
        for (m,scope,cur),vals in classified.items():
            if len(vals)==1:
                add(info["isin"],scope,cur,m,start,end,next(iter(vals)),fid,info["publication_date"],
                    "rozdzielenie_bloków_konsolidacji"+("+okres_odtworzony" if inferred else ""),1)

    for r in db.execute("SELECT * FROM v_metric_candidates"):
        if r["filing_id"] in split_filings and r["source"]!="OAM_XBRL":continue
        if r["metric"] in ("capex", "depreciation", "cost_of_sales") and r["source"] != "OAM_XBRL":
            # Broad labels in selected forms do not establish the precise cash or expense definition.
            continue
        s, e, inferred = fiscal_period(r["filing_id"],parse_date(r["period_start"]),parse_date(r["period_end"]))
        method = "raport_okres_odtworzony" if inferred else "raport_bieżący"
        if r["source"].endswith("_EQUITY_COMPONENTS"):
            method = "suma_kapitalu_dominujacej_i_niekontrolujacych" + ("+okres_odtworzony" if inferred else "")
        add(r["isin"], r["scope"], r["currency"], r["metric"], s, e, r["value_base"],
            r["filing_id"], r["publication_date"], method, 0 if r["source"] == "OAM_XBRL" else 1)

    # Missing quarter index can be restored from an explicit cumulative header.
    for r in db.execute("""SELECT f.id,f.isin,f.publication_date,f.period_start,f.period_end,
                    x.scope,x.currency,x.metric,min(x.value_base) AS value_base
                    FROM filings f CROSS JOIN facts x ON f.id=x.filing_id WHERE f.status='ok' AND f.fiscal_quarter IS NULL
                    AND x.role='current' AND x.value_base IS NOT NULL AND x.metric IS NOT NULL
                    GROUP BY f.id,x.scope,x.currency,x.metric HAVING count(DISTINCT x.value_base)=1"""):
        if effective_q.get(r["id"]) not in (1,2,3,4) or r["metric"] in ("capex","depreciation","cost_of_sales"):continue
        add(r["isin"],r["scope"],r["currency"],r["metric"],parse_date(r["period_start"]),parse_date(r["period_end"]),
            r["value_base"],r["id"],r["publication_date"],"kwartał_z_jawnego_zakresu",1)

    # Detailed labels in selected forms are accepted only when they identify the
    # specific position without a broader or ambiguous definition.
    precise=defaultdict(list)
    for r in db.execute("""SELECT f.id,f.isin,f.publication_date,f.period_start,f.period_end,
                 x.scope,x.currency,x.label,x.metric,x.value_base FROM facts x NOT INDEXED CROSS JOIN filings f ON f.id=x.filing_id
                 WHERE f.status='ok' AND x.role='current' AND x.value_base IS NOT NULL
                 AND x.metric IN ('cost_of_sales','depreciation','receivables','payables','debt','capex')"""):
        label=re.sub(r"^[ivxlcdm]+[.)]\s*","",normalized(r["label"])).strip()
        m=None
        if re.fullmatch(r"koszt wlasny sprzedazy|koszt(?:y)? sprzedanych produktow(?:,? uslug)?(?:,? towarow)?(?: i materialow)?",label):
            m="cost_of_sales"
        elif re.fullmatch(r"amortyzacja(?: / depreciation)?",label):m="depreciation"
        elif re.fullmatch(r"naleznosci (?:handlowe|z tytulu dostaw i uslug)",label):m="trade_receivables"
        elif re.fullmatch(r"zobowiazania (?:handlowe|z tytulu dostaw i uslug)",label):m="trade_payables"
        elif re.fullmatch(r"zobowiazania krotkoterminowe z tytulu kredytow i pozyczek|krotkoterminowe kredyty i pozyczki|kredyty i pozyczki krotkoterminowe",label):m="borrowings_current"
        elif re.fullmatch(r"zobowiazania dlugoterminowe z tytulu kredytow i pozyczek|dlugoterminowe kredyty i pozyczki|kredyty i pozyczki dlugoterminowe",label):m="borrowings_noncurrent"
        if not m or r["id"] in split_filings:continue
        start,end,inferred=fiscal_period(r["id"],parse_date(r["period_start"]),parse_date(r["period_end"]))
        add(r["isin"],r["scope"],r["currency"],m,start,end,r["value_base"],r["id"],r["publication_date"],
            "ścisła_etykieta_formularza"+("+okres_odtworzony" if inferred else ""),1)

    # Explicit prior-period columns are usable only when both full date ranges are present.
    # Stock comparative columns may refer to a different date, so they are excluded here.
    sql = """SELECT f.isin,f.id,f.publication_date,f.period_start,f.period_end,
                    c.table_context,x.scope,x.currency,x.metric,x.value_base
             FROM filings f JOIN filing_context c ON c.filing_id=f.id
             JOIN facts x ON x.filing_id=f.id WHERE f.status='ok' AND x.role='comparison'
               AND x.metric_kind='flow' AND x.value_base IS NOT NULL"""
    contexts = {}
    for r in db.execute(sql):
        if r["id"] not in contexts:
            ranges = list(dict.fromkeys((parse_date(valid_date(a)), parse_date(valid_date(b)))
                                       for a, b in period_ranges(r["table_context"] or "")))
            s, e = parse_date(r["period_start"]), parse_date(r["period_end"])
            prior = [p for p in ranges if all(p) and s and e and 350 <= (e-p[1]).days <= 380
                     and abs(days(*p)-days(s,e)) <= 7]
            contexts[r["id"]] = prior[0] if len(prior)==1 and (s,e) in ranges else None
        p = contexts[r["id"]]
        if p and r["id"] not in split_filings and r["metric"] not in ("capex", "cost_of_sales", "depreciation"):
            add(r["isin"], r["scope"], r["currency"], r["metric"], *p, r["value_base"],
                r["id"], r["publication_date"], "kolumna_porównawcza", 2)

    # Explicit IFRS concepts use document context dates and dimensionless facts.
    rows = db.execute("""SELECT f.isin, f.id, f.report_type, f.scope, f.publication_date,
                         x.concept,x.context_start,x.context_end,x.unit_name,x.numeric_value
                         FROM xbrl_facts x JOIN filings f ON x.filing_id=f.id
                         WHERE x.dimensions='[]' AND x.numeric_value IS NOT NULL
                         AND x.concept LIKE 'ifrs-full:%'""")
    for r in rows:
        metric = XBRL.get(r["concept"].split(":")[-1])
        if metric:
            scope = {"SRR":"consolidated", "RR":"standalone"}.get(r["report_type"], r["scope"])
            add(r["isin"], scope, (r["unit_name"] or "").split(":")[-1], metric,
                parse_date(r["context_start"]), parse_date(r["context_end"]), r["numeric_value"],
                r["id"], r["publication_date"], "kontekst_XBRL", 0)

    # PDF balance rows require two independent anchors (same document, dates, scale).
    # If numeric note references occupy a column, the final two values must be the two dated amounts.
    pdf_rows=defaultdict(list)
    for r in db.execute("""SELECT p.*,f.isin,f.scope,f.currency,f.publication_date,f.period_start,f.period_end
                         FROM pdf_statement_rows p JOIN filings f ON f.id=p.filing_id
                         WHERE p.statement='balance' AND f.status='ok' AND p.metric IS NOT NULL"""):
        pdf_rows[(r["filing_id"],r["document"],r["page"],r["row_no"])].append(r)
    pdf_tables=defaultdict(list)
    for (fid,doc,page,number), cells in pdf_rows.items():
        first=cells[0]
        if first["scope"]!="consolidated" or ("skonsolidowan" not in normalized(doc) and "zakres_pdf=consolidated" not in (first["header"] or "")):
            continue
        if "zakres_pdf=standalone" in (first["header"] or ""):continue
        if first["currency"] not in CURRENCIES:
            continue
        _,end,_=fiscal_period(fid,parse_date(first["period_start"]),parse_date(first["period_end"]))
        dates=[parse_date(valid_date(x)) for x in re.findall(DATE_PATTERN,first["header"] or "")]
        if not end or len(dates)<2 or dates[-2]!=end or not dates[-1] or dates[-1]>=end:
            continue
        cells=sorted(cells,key=lambda r:r["column_no"])
        if len(cells) not in (2,3) or (len(cells)==3 and "nota" not in normalized(first["header"] or "")):
            continue
        pdf_tables[(fid,doc,end,first["currency"],dates[-1])].append((first,cells[-2]["numeric_value"],cells[-1]["numeric_value"]))
    for (fid,doc,end,cur,comparison_end), rows in pdf_tables.items():
        anchors=defaultdict(set)
        for r,current,prior in rows:
            m=r["metric"]
            if m not in ("assets","equity","liabilities","assets_current","liabilities_current"):
                continue
            key=(r["isin"],r["scope"],cur,m,None,end)
            observed={x[3] for x in candidates.get(key,[]) if x[2]==fid}
            if len(observed)==1 and current not in (0,None):
                expected=next(iter(observed))
                for scale in (1,1000,1000000):
                    if expected!=0 and abs(current*scale-expected)<=max(scale,abs(expected)*0.0005):
                        anchors[scale].add(m)
        scales=[k for k,v in anchors.items() if len(v)>=2]
        if len(scales)!=1:
            continue
        scale=scales[0]
        audit["PDF_zgodny_z_2_kotwicami"]+=1
        for r,current,prior in rows:
            label=normalized(r["label"])
            m=r["metric"]
            if m=="receivables" and ("dostaw i uslug" in label or "handlow" in label) and "pozostal" not in label:m="trade_receivables"
            elif m=="payables" and ("dostaw i uslug" in label or "handlow" in label) and "pozostal" not in label:m="trade_payables"
            if m not in ("assets_current","assets_noncurrent","liabilities_current","liabilities_noncurrent","inventory","cash","trade_receivables","trade_payables"):
                continue
            if current is None or prior is None or current<0 or prior<0:continue
            for dt,val in ((end,current),(comparison_end,prior)):
                add(r["isin"],r["scope"],cur,m,None,dt,val*scale,fid,r["publication_date"],
                    "PDF_2_kotwice:strona="+str(r["page"])+":skala="+str(scale)+":kotwice="+",".join(sorted(anchors[scale])),3)

    # Cash-flow tables have two or three period columns. Identify current and
    # matched comparative columns from the actual header, then verify two subtotals.
    cash_rows=defaultdict(list)
    for r in db.execute("""SELECT p.*,f.isin,f.scope,f.currency,f.publication_date,f.period_start,f.period_end
                         FROM pdf_statement_rows p JOIN filings f ON f.id=p.filing_id
                         WHERE p.statement='cash_flow' AND f.status='ok' AND
                         (p.metric IN ('operating_cash_flow','investing_cash_flow','financing_cash_flow','capex')
                          OR lower(p.label) LIKE '%nabycie%' OR lower(p.label) LIKE '%zakup%')"""):
        cash_rows[(r["filing_id"],r["document"],r["page"],r["row_no"])].append(r)
    cash_tables=defaultdict(list)
    for (fid,doc,page,number), cells in cash_rows.items():
        first=cells[0]
        if first["scope"]!="consolidated" or ("skonsolidowan" not in normalized(doc) and "zakres_pdf=consolidated" not in (first["header"] or "")):continue
        if "zakres_pdf=standalone" in (first["header"] or "") or first["currency"] not in CURRENCIES:continue
        start,end,_=fiscal_period(fid,parse_date(first["period_start"]),parse_date(first["period_end"]))
        if not start or not end:continue
        arrays=[[parse_date(valid_date(x)) for x in re.findall(DATE_PATTERN,line)] for line in (first["header"] or "").split(" | ")]
        matches=[]
        for i,a in enumerate(arrays):
            if len(a) not in (2,3) or not all(a) or a[0]!=start:continue
            for b in arrays[i+1:]:
                if len(b)!=len(a) or not all(b) or b[0]!=end:continue
                for j in range(1,len(a)):
                    if 350<=(end-b[j]).days<=380 and abs(days(start,end)-days(a[j],b[j]))<=7:
                        matches.append((len(a),j,a[j],b[j]))
        matches=list(dict.fromkeys(matches))
        if len(matches)!=1:continue
        n,j,prior_start,prior_end=matches[0]
        cells=sorted(cells,key=lambda r:r["column_no"])
        if len(cells)==n+1 and "nota" in normalized(first["header"] or ""):cells=cells[-n:]
        if len(cells)!=n:continue
        cash_tables[(fid,doc,start,end,first["currency"],prior_start,prior_end)].append((first,cells[0]["numeric_value"],cells[j]["numeric_value"]))
    for (fid,doc,start,end,cur,prior_start,prior_end), rows in cash_tables.items():
        anchors=defaultdict(set)
        for r,current,prior in rows:
            m=r["metric"]
            if m not in ("operating_cash_flow","investing_cash_flow","financing_cash_flow"):continue
            observed={x[3] for x in candidates.get((r["isin"],r["scope"],cur,m,start,end),[]) if x[2]==fid}
            if len(observed)==1 and current not in (0,None):
                expected=next(iter(observed))
                for scale in (1,1000,1000000):
                    if expected!=0 and abs(current*scale-expected)<=max(scale,abs(expected)*0.0005):anchors[scale].add(m)
        scales=[k for k,v in anchors.items() if len(v)>=2]
        if len(scales)!=1:continue
        scale=scales[0]
        components=defaultdict(list)
        for r,current,prior in rows:
            label=normalized(r["label"])
            if current is None or prior is None or not re.search(r"wydatki.*(?:nabycie|zakup)|(?:nabycie|zakup)",label):continue
            if re.search(r"rzeczow.*aktywow trwalych.*(?:i|oraz) wartosci niematerialn",label):
                components["combined"].append((r,abs(current),abs(prior)))
            elif re.search(r"rzeczow.*aktywow trwalych|srodkow trwalych",label) and "niematerialn" not in label:
                components["ppe"].append((r,abs(current),abs(prior)))
            elif re.search(r"wartosci niematerialn",label) and "rzeczow" not in label:
                components["intangibles"].append((r,abs(current),abs(prior)))
        def unique(rows):
            return rows[0] if rows and len({(r[1],r[2]) for r in rows})==1 else None
        combined=unique(components["combined"])
        ppe=unique(components["ppe"]);intang=unique(components["intangibles"])
        if combined:
            r,current,prior=combined;method="łączna_pozycja"
            if ppe and intang and (abs(current-ppe[1]-intang[1])>1 or abs(prior-ppe[2]-intang[2])>1):continue
        elif ppe and intang:
            r=ppe[0];current=ppe[1]+intang[1];prior=ppe[2]+intang[2];method="suma_rzeczowych_i_niematerialnych"
        else:continue
        for st,en,val in ((start,end,current),(prior_start,prior_end,prior)):
            add(r["isin"],r["scope"],cur,"capex",st,en,val*scale,fid,r["publication_date"],
                "PDF_CF_2_kotwice:"+method+":strona="+str(r["page"])+":skala="+str(scale),3)

    facts = {}
    for key, values in candidates.items():
        # A conflicting set at the same rank/publication is ambiguous. Retain the ambiguity in counts.
        rank = min(x[0] for x in values)
        best = [x for x in values if x[0]==rank]
        newest = max(x[1] for x in best)
        best = [x for x in best if x[1]==newest]
        if max(x[3] for x in best) - min(x[3] for x in best) > 0.01:
            audit["konflikt_wersji"] += 1
            continue
        chosen = sorted(best, key=lambda x:x[2])[0]
        facts[key] = (chosen[3], chosen[2], chosen[4])
        audit[chosen[4]] += 1

    # Balance checks on the canonical, same-scope and same-currency snapshot.
    # An inconsistent balance is quarantined for ratio calculation; the precise
    # source values and IDs remain in the audit export and raw SQLite tables.
    balances=defaultdict(dict)
    for (isin,scope,cur,m,start,end), item in facts.items():
        if m in STOCK:
            balances[(isin,scope,cur,end)][m]=item
    balance_checks=[]
    for (isin,scope,cur,end), items in balances.items():
        assets=items.get("assets");equity=items.get("equity");liabilities=items.get("liabilities")
        parts=[items.get("liabilities_current"),items.get("liabilities_noncurrent")]
        subtotal=sum(x[0] for x in parts) if all(parts) else None
        total=liabilities[0] if liabilities else subtotal
        residual=assets[0]-equity[0]-total if assets and equity and total is not None else None
        component_residual=liabilities[0]-subtotal if liabilities and subtotal is not None else None
        tolerance=max(1000,abs(assets[0])*0.001) if assets else max(1000,abs(total or 0)*0.001)
        review=(residual is not None and abs(residual)>tolerance) or (component_residual is not None and abs(component_residual)>tolerance)
        status="review" if review else "within_tolerance" if residual is not None else "insufficient"
        balance_checks.append({"isin":isin,"scope":scope,"currency":cur,"period_end":end.isoformat(),
           "assets":assets[0] if assets else None,"equity":equity[0] if equity else None,
           "liabilities":total,"liability_components":subtotal,"residual":residual,
           "components_residual":component_residual,"tolerance":tolerance,"status":status,
           "filings":"|".join(sorted({x[1] for x in items.values()}))})
        audit["bilans_"+status]+=1
        if review:
            for m in items:facts.pop((isin,scope,cur,m,None,end),None)
    write_csv(target,"bilans_kontrola_analityczna.csv",["isin","scope","currency","period_end","assets","equity","liabilities","liability_components","residual","components_residual","tolerance","status","filings"],balance_checks)

    for key,operating in list(facts.items()):
        isin,scope,cur,metric,start,end=key
        if metric!="operating_income":continue
        target_key=(isin,scope,cur,"ebitda",start,end)
        da=facts.get((isin,scope,cur,"depreciation",start,end))
        if target_key not in facts and da and operating[1]==da[1] and da[0]>=0:
            facts[target_key]=(operating[0]+da[0],operating[1],"EBIT_plus_amortyzacja")
            audit["EBIT_plus_amortyzacja"]+=1

    # Explicit period endpoints only. Prefer consolidated within the observed period.
    series = defaultdict(dict)
    for (isin, scope, cur, metric, start, end), value in facts.items():
        series[(isin, scope, cur)][(metric, start, end)] = value
    result, lineage = [], []
    for (isin, scope, cur), values in series.items():
        ends = sorted({e for m,s,e in values if m in FLOW})
        by_end = defaultdict(list)
        for m,s,e in values:
            if m in FLOW:
                by_end[e].append(s)
        # Identify fiscal-year starts from duration and adjacent explicit cumulative periods.
        for end in ends:
            starts = set(by_end[end])
            for start in sorted(starts):
                duration = days(start,end)
                q = min(4,max(1,round(duration/91.3125)))
                declared=hints.get((isin,scope,cur,start,end),set())
                if declared and q not in declared:
                    continue
                if not 70*q <= duration <= 110*q:
                    continue
                prev_ends = [e for e in ends if e<end and 70 <= (end-e).days <= 110
                             and start in by_end[e]]
                previous = max(prev_ends) if len(prev_ends)==1 else None
                # A non-first quarter requires an observed previous cumulative period.
                modes = [("ytd", start)]
                if q==4 and 340<=duration<=390:
                    modes.append(("fy",start))
                if q==1:
                    modes.append(("quarter",start))
                elif previous:
                    modes.append(("quarter",previous+timedelta(days=1)))
                for mode, interval_start in modes:
                    record = {"isin":isin,"scope":scope,"currency":cur,"perspective":PERIODS[mode],
                              "period_start":interval_start.isoformat(),"period_end":end.isoformat(),
                              "days":days(interval_start,end),"fiscal_quarter":q}
                    rid = "|".join(str(record[k]) for k in ("isin","scope","currency","perspective","period_start","period_end"))
                    record["period_id"]=rid
                    def store(metric, item):
                        if item:
                            record[metric]=item[0]
                            lineage.append({"period_id":rid,"metric":metric,"method":item[2],"filings":item[1],"value":item[0]})
                    for metric in FLOW:
                        current = values.get((metric,start,end))
                        if mode=="quarter" and q>1:
                            prior=values.get((metric,start,previous))
                            if current and prior:
                                store(metric,(current[0]-prior[0],current[1]+"|"+prior[1],"różnica_narastających"))
                        else:
                            store(metric,current)
                    if not any(k in record for k in FLOW):
                        continue
                    for metric in STOCK:
                        store(metric, values.get((metric,None,end)))
                        store("opening_"+metric,values.get((metric,None,interval_start-timedelta(days=1))))
                    result.append(record)

    # Build TTM only from four consecutive, exact, nonoverlapping quarters.
    quarter_by_end = defaultdict(list)
    for row in result:
        if row["perspective"] == PERIODS["quarter"]:
            quarter_by_end[(row["isin"],row["scope"],row["currency"],row["period_end"])].append(row)
    for row in list(result):
        if row["perspective"] != PERIODS["quarter"]:
            continue
        chain=[row]
        while len(chain)<4:
            preceding=(parse_date(chain[-1]["period_start"])-timedelta(days=1)).isoformat()
            options=quarter_by_end.get((row["isin"],row["scope"],row["currency"],preceding),[])
            if len(options)!=1:
                break
            chain.append(options[0])
        if len(chain)!=4:
            continue
        first=chain[-1]
        new={k:row[k] for k in ("isin","scope","currency","period_end","fiscal_quarter")}
        new.update(perspective=PERIODS["ttm"],period_start=first["period_start"],
                   days=days(parse_date(first["period_start"]),parse_date(row["period_end"])))
        new["period_id"]="|".join(str(new[k]) for k in ("isin","scope","currency","perspective","period_start","period_end"))
        for metric in FLOW:
            if all(metric in r for r in chain):
                new[metric]=sum(r[metric] for r in chain)
                lineage.append({"period_id":new["period_id"],"metric":metric,"method":"suma_4_kwartałów",
                                "filings":"|".join(r["period_id"] for r in chain),"value":new[metric]})
        for metric in STOCK:
            if metric in row:
                new[metric]=row[metric]
                lineage.append({"period_id":new["period_id"],"metric":metric,"method":"stan_zamknięcia_TTM","filings":row["period_id"],"value":new[metric]})
            if "opening_"+metric in first:
                new["opening_"+metric]=first["opening_"+metric]
                lineage.append({"period_id":new["period_id"],"metric":"opening_"+metric,"method":"stan_otwarcia_TTM","filings":first["period_id"],"value":new["opening_"+metric]})
        if any(m in new for m in FLOW):result.append(new)

    # TTM can also be reconstructed algebraically from the preceding full year and two
    # matching YTD periods. This recovers periods even with a missing quarter.
    period_index=defaultdict(list)
    for r in result:
        period_index[(r["isin"],r["scope"],r["currency"],r["perspective"])].append(r)
    ttm_existing={tuple(r[k] for k in ("isin","scope","currency","period_end")):r for r in result if r["perspective"]==PERIODS["ttm"]}
    for row in list(result):
        if row["perspective"] not in (PERIODS["fy"],PERIODS["ytd"]):continue
        start,end=parse_date(row["period_start"]),parse_date(row["period_end"])
        key=(row["isin"],row["scope"],row["currency"])
        if row["perspective"]==PERIODS["fy"]:
            ttm_start=start
            inputs=[row]
        else:
            if row["fiscal_quarter"]==4:continue
            fiscal=[r for r in period_index[(*key,PERIODS["fy"])] if parse_date(r["period_end"])==start-timedelta(days=1)]
            ytd=[r for r in period_index[(*key,PERIODS["ytd"])] if 350<=(end-parse_date(r["period_end"])).days<=380
                 and 350<=(start-parse_date(r["period_start"])).days<=380 and r["fiscal_quarter"]==row["fiscal_quarter"]]
            if len(fiscal)!=1 or len(ytd)!=1 or fiscal[0]["period_start"]!=ytd[0]["period_start"]:continue
            ttm_start=parse_date(ytd[0]["period_end"])+timedelta(days=1)
            inputs=[fiscal[0],row,ytd[0]]
        k=(*key,row["period_end"])
        existing=ttm_existing.get(k)
        if existing and existing["period_start"]!=ttm_start.isoformat():continue
        new=existing or {x:row[x] for x in ("isin","scope","currency","period_end","fiscal_quarter")}
        if not existing:
            new.update(perspective=PERIODS["ttm"],period_start=ttm_start.isoformat(),days=days(ttm_start,end))
            new["period_id"]="|".join(str(new[x]) for x in ("isin","scope","currency","perspective","period_start","period_end"))
        for m in FLOW:
            if all(m in a for a in inputs):
                value=inputs[0][m] if len(inputs)==1 else inputs[0][m]+inputs[1][m]-inputs[2][m]
                if m in new:
                    if abs(new[m]-value)>max(1,abs(value)*0.001):
                        audit["TTM_niezgodność_metod"]+=1
                        new.pop(m)
                else:
                    new[m]=value
                    lineage.append({"period_id":new["period_id"],"metric":m,"method":"rok_jako_TTM" if len(inputs)==1 else "FY+YTD-YTD_r/r",
                        "filings":"|".join(a["period_id"] for a in inputs),"value":value})
        for m in STOCK:
            if m in row:new[m]=row[m]
            base=series[key].get((m,None,ttm_start-timedelta(days=1)))
            if base:new["opening_"+m]=base[0]
        if not existing and any(m in new for m in FLOW):
            result.append(new);ttm_existing[k]=new

    # Single currency and scope per company and actual interval. Avoid mixed-scope ranking.
    preferred={}
    for row in result:
        key=tuple(row[k] for k in ("isin","perspective","period_start","period_end"))
        score=(row["scope"]=="consolidated",row["currency"]=="PLN",sum(m in row for m in METRICS))
        if key not in preferred or score>preferred[key][0]:
            preferred[key]=(score,row)
    result=[v[1] for v in preferred.values()]
    collisions=Counter((r["isin"],r["perspective"],r["period_end"]) for r in result)
    result=[r for r in result if collisions[(r["isin"],r["perspective"],r["period_end"])]==1]
    index=defaultdict(list)
    for row in result:index[(row["isin"],row["scope"],row["currency"],row["perspective"])].append(row)
    for row in result:
        end=parse_date(row["period_end"]);start=parse_date(row["period_start"])
        peers=[r for r in index[(row["isin"],row["scope"],row["currency"],row["perspective"])]
               if 350<=(end-parse_date(r["period_end"])).days<=380
               and 350<=(start-parse_date(r["period_start"])).days<=380]
        if len(peers)==1:
            for m in ("revenue","operating_income","net_income"):
                if m in peers[0]:row["prior_"+m]=peers[0][m]
        if "liabilities" not in row and all(m in row for m in ("liabilities_current","liabilities_noncurrent")):
            row["liabilities"]=row["liabilities_current"]+row["liabilities_noncurrent"]
            lineage.append({"period_id":row["period_id"],"metric":"liabilities","method":"suma_zobowiązań","filings":"patrz składniki","value":row["liabilities"]})
    ids={r["period_id"]:r for r in result}
    fields=["period_id","isin","scope","currency","perspective","period_start","period_end","days","fiscal_quarter"]+METRICS+["opening_"+m for m in STOCK]+["prior_"+m for m in ("revenue","operating_income","net_income")]
    write_csv(target,"analiza_finansowa.csv",fields,result)
    write_csv(target,"slad_obliczen.csv",["period_id","metric","method","filings","value"],lineage)
    write_csv(target,"pochodzenie_danych.csv",["period_id","metric","method","filings","value"],[r for r in lineage if r["period_id"] in ids and r["metric"] in ids[r["period_id"]]])
    coverage=Counter((r["perspective"],r["period_end"][:4],m) for r in result for m in METRICS if m in r)
    write_csv(target,"pokrycie_analizy.csv",["perspective","year","metric","count"],
              [dict(zip(("perspective","year","metric","count"),(*k,v))) for k,v in sorted(coverage.items())])
    from bisect import bisect_left,bisect_right
    history=defaultdict(list)
    for r in db.execute("SELECT isin,date,close,currency FROM quotes WHERE close>0 ORDER BY isin,date"):
        history[r["isin"]].append((r["date"],r["close"],r["currency"]))
    dates={i:[x[0] for x in q] for i,q in history.items()}
    per_share=defaultdict(list)
    for r in db.execute("""SELECT f.isin,f.publication_date,f.fiscal_year,f.fiscal_quarter,f.id,
                  x.metric,x.scope,x.currency,x.label,x.value_base FROM facts x NOT INDEXED CROSS JOIN filings f ON f.id=x.filing_id
                  WHERE f.status='ok' AND f.fiscal_quarter=4 AND x.role='current' AND x.currency='PLN'
                  AND x.metric IN ('eps','book_value_per_share') AND x.value_base IS NOT NULL"""):
        if r["scope"] not in ("consolidated","standalone") or "rozwodnion" in normalized(r["label"]):continue
        per_share[(r["isin"],r["publication_date"],r["fiscal_year"],r["fiscal_quarter"],r["scope"],r["metric"])].append((r["value_base"],r["id"]))
    official={}
    if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='valuation_quotes'").fetchone():
        for q in db.execute("SELECT isin,date,close,currency,source_url FROM valuation_quotes"):
            official[(q["isin"],q["date"])]=(q["close"],q["currency"],q["source_url"])
    publications=[]
    published=db.execute("""SELECT f.isin,f.publication_date,f.fiscal_year,f.fiscal_quarter,
                      min(f.id) filing_id FROM filings f WHERE status='ok' AND publication_date IS NOT NULL
                      AND fiscal_year IS NOT NULL AND fiscal_quarter BETWEEN 1 AND 4
                      GROUP BY f.isin,f.publication_date,f.fiscal_year,f.fiscal_quarter""")
    for r in published:
        isin,pub=r["isin"],r["publication_date"]
        if isin not in history:continue
        ix=bisect_left(dates[isin],pub)-1
        after=bisect_right(dates[isin],pub)
        if ix<0:continue
        prior=history[isin][ix]
        if (parse_date(pub)-parse_date(prior[0])).days>10:continue
        event=dict(r,reference_date=prior[0],reference_close=prior[1])
        for n in (1,5,20):
            j=after+n-1
            if j<len(history[isin]):
                dt,close,cur=history[isin][j]
                if (parse_date(dt)-parse_date(pub)).days<=n*3+7:
                    event["close_"+str(n)]=close
                    event["date_"+str(n)]=dt
        # Only a price with explicit PLN currency and annual reported per-share inputs
        # can enter valuation calculations.
        valuation=None
        if after<len(history[isin]):
            dt,close,cur=history[isin][after]
            valuation=official.get((isin,dt))
            if valuation is None and cur=="PLN":
                valuation=(close,cur,"https://www.gpw.pl/archiwum-notowan")
            if (parse_date(dt)-parse_date(pub)).days>10:valuation=None
        if valuation and valuation[1]=="PLN":
            event["valuation_close"]=valuation[0]
            event["valuation_date"]=dt
            event["valuation_price_source"]=valuation[2]
            key=(isin,pub,r["fiscal_year"],r["fiscal_quarter"])
            for scope in ("consolidated","standalone"):
                eps=per_share.get((*key,scope,"eps"),[])
                bv=per_share.get((*key,scope,"book_value_per_share"),[])
                if eps or bv:
                    for m,vals in (("annual_eps",eps),("book_value_per_share",bv)):
                        if len(set(v[0] for v in vals))==1:
                            event[m]=vals[0][0]
                            event[m+"_filing"]=vals[0][1]
                    break
        publications.append(event)
    write_csv(target,"reakcje_na_raporty.csv",["isin","publication_date","fiscal_year","fiscal_quarter","filing_id",
              "reference_date","reference_close","close_1","date_1","close_5","date_5","close_20","date_20","valuation_close","valuation_date","valuation_price_source","annual_eps","annual_eps_filing","book_value_per_share","book_value_per_share_filing"],publications)
    sectors=json.loads((Path(__file__).parent.parent/"seed"/"sectors.json").read_text(encoding="utf-8"))
    dim=[]
    for company in db.execute("SELECT isin,symbol,name FROM companies ORDER BY symbol"):
        sector=sectors.get(company["isin"],"Brak klasyfikacji")
        financial=any(x in normalized(sector) for x in ("banki","ubezpieczen","maklerskie","zarzadzanie aktywami","dzialalnosc inwestycyjna","wierzytelnosci"))
        dim.append(dict(company,sector=sector,group="Finanse" if financial else "Pozostałe"))
    write_csv(target,"spolki_analityczne.csv",["isin","symbol","name","sector","group"],dim)
    print("Analityka:",len(result),"okresów",dict(audit),flush=True)
    (target/"audyt_analityki.json").write_text(json.dumps({"periods":len(result),"methods":dict(audit)},ensure_ascii=False,indent=2),encoding="utf-8")
