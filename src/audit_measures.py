"""Independent, row-level reference for the 71 Power BI measures.

Coverage is the number of issuers with the inputs required by a measure, not simply
the number present in the fact table. Distinct scopes and currencies were resolved
upstream. Market measures have their own natural date grain.
"""
from __future__ import annotations
import csv
import json
from collections import defaultdict, Counter
from math import isclose
from datetime import date
from pathlib import Path
from statistics import median

ROOT=Path(__file__).parent.parent
EXPORT=ROOT/"data/export"
PERSPECTIVES=("Kwartał","Narastająco","Rok","Ostatnie 12 miesięcy")
CHECKS=(("2025-12-31","Rok"),("2026-09-30","Kwartał"),("2026-09-30","Narastająco"),("2026-09-30","Ostatnie 12 miesięcy"))

def read(path):
    with path.open(encoding="utf-8-sig",newline="") as file:
        yield from csv.DictReader(file,delimiter=";")

def num(r,m):
    v=r.get(m)
    return float(v) if v not in (None,"") else None

def complete(r,*keys):
    return all(num(r,k) is not None for k in keys)

def pos(r,k):
    return num(r,k) is not None and num(r,k)>0

def avg(r,k):
    return (num(r,k)+num(r,"opening_"+k))/2

def div(a,b):
    return a/b if b>0 else None

def val(r,*keys):
    return tuple(num(r,k) for k in keys)

def row_values(r,group):
    out={}
    def add(name,keys,fn,cond=True):
        if cond and complete(r,*keys):
            v=fn()
            if v is not None:out[name]=v
    def simple(name,key):add(name,[key],lambda:num(r,key))
    def ratio(name,n,d,cond=True):
        add(name,[n,d],lambda:div(num(r,n),num(r,d)),cond)
    industrial=group!="Finanse"
    for name,key in [("Przychody","revenue"),("EBIT","operating_income"),("Zysk netto","net_income"),
        ("Zysk netto jednostki dominującej","net_income_parent"),("Zysk przed opodatkowaniem","pretax_income"),
        ("Aktywa","assets"),("Aktywa obrotowe","assets_current"),("Aktywa trwałe","assets_noncurrent"),
        ("Kapitał własny","equity"),("Zobowiązania","liabilities"),("Zobowiązania krótkoterminowe","liabilities_current"),
        ("Zobowiązania długoterminowe","liabilities_noncurrent"),("Środki pieniężne","cash"),("Zapasy","inventory"),
        ("CFO","operating_cash_flow"),("CFI","investing_cash_flow"),("CFF","financing_cash_flow"),("Wynik EBITDA","ebitda")]:
        simple(name,key)
    for name,key in [("Dynamika przychodów r/r","revenue"),("Dynamika EBIT r/r","operating_income"),("Dynamika zysku netto r/r","net_income")]:
        add(name,[key,"prior_"+key],lambda:div(num(r,key)-num(r,"prior_"+key),num(r,"prior_"+key)))
    for name,key in [("Marża operacyjna","operating_income"),("Marża netto","net_income"),("Marża EBITDA","ebitda"),("Marża przepływów operacyjnych","operating_cash_flow")]:ratio(name,key,"revenue",industrial)
    for name,key in [("ROA","assets"),("ROE","equity")]:
        add(name,["net_income",key,"opening_"+key],lambda:div(num(r,"net_income"),avg(r,key)),pos(r,key) and pos(r,"opening_"+key))
    add("Rotacja aktywów",["revenue","assets","opening_assets"],lambda:div(num(r,"revenue"),avg(r,"assets")))
    add("Mnożnik kapitałowy",["assets","opening_assets","equity","opening_equity"],lambda:div(avg(r,"assets"),avg(r,"equity")),pos(r,"equity") and pos(r,"opening_equity"))
    add("ROE DuPonta",["net_income","revenue","assets","opening_assets","equity","opening_equity"],lambda:(num(r,"net_income")/num(r,"revenue"))*(num(r,"revenue")/avg(r,"assets"))*(avg(r,"assets")/avg(r,"equity")),all(pos(r,k) for k in ("revenue","assets","opening_assets","equity","opening_equity")))
    bridge=["revenue","operating_income","prior_revenue","prior_operating_income"]
    if complete(r,*bridge) and pos(r,"revenue") and pos(r,"prior_revenue"):
        rev,ebit,prev_rev,prev_ebit=val(r,*bridge)
        out["Wpływ zmiany przychodów na EBIT"]=(rev-prev_rev)*prev_ebit/prev_rev
        out["Wpływ zmiany marży na EBIT"]=rev*(ebit/rev-prev_ebit/prev_rev)
        out["Zmiana EBIT – porównywalna próba"]=ebit-prev_ebit
    ratio("Current Ratio","assets_current","liabilities_current",industrial)
    add("Quick Ratio",["assets_current","inventory","liabilities_current"],lambda:div(num(r,"assets_current")-num(r,"inventory"),num(r,"liabilities_current")),industrial)
    ratio("Cash Ratio","cash","liabilities_current",industrial)
    add("Kapitał obrotowy netto",["assets_current","liabilities_current"],lambda:num(r,"assets_current")-num(r,"liabilities_current"))
    for name,key,denom in [("DSO","trade_receivables","revenue"),("DIO","inventory","cost_of_sales"),("DPO","trade_payables","cost_of_sales")]:
        add(name,[key,"opening_"+key,denom],lambda:div(avg(r,key)*num(r,"days"),num(r,denom) if denom=="revenue" else abs(num(r,denom))),industrial)
    keys=["trade_receivables","opening_trade_receivables","inventory","opening_inventory","trade_payables","opening_trade_payables","revenue","cost_of_sales"]
    add("CCC",keys,lambda:(avg(r,"trade_receivables")/num(r,"revenue")+(avg(r,"inventory")-avg(r,"trade_payables"))/abs(num(r,"cost_of_sales")))*num(r,"days"),
        industrial and pos(r,"revenue") and num(r,"cost_of_sales") not in (0,None))
    ratio("Ogólne zadłużenie","liabilities","assets")
    ratio("Udział kapitału własnego","equity","assets")
    debtkeys=["borrowings_current","borrowings_noncurrent"]
    def debt():return num(r,debtkeys[0])+num(r,debtkeys[1])
    add("Dług finansowy – kredyty i pożyczki",debtkeys,debt)
    add("Dług netto",debtkeys+["cash"],lambda:debt()-num(r,"cash"))
    add("Debt to Equity",debtkeys+["equity"],lambda:div(debt(),num(r,"equity")),industrial)
    add("Net Debt / EBITDA",debtkeys+["cash","ebitda"],lambda:div(debt()-num(r,"cash"),num(r,"ebitda")),industrial and r["perspective"] in ("Rok","Ostatnie 12 miesięcy"))
    add("Pokrycie odsetek",["operating_income","interest_expense"],lambda:div(num(r,"operating_income"),abs(num(r,"interest_expense"))),industrial)
    add("Nakłady inwestycyjne (CAPEX)",["capex"],lambda:abs(num(r,"capex")))
    add("FCF",["operating_cash_flow","capex"],lambda:num(r,"operating_cash_flow")-abs(num(r,"capex")))
    ratio("Cash Conversion Ratio","operating_cash_flow","net_income")
    add("Intensywność inwestycji",["capex","revenue"],lambda:div(abs(num(r,"capex")),num(r,"revenue")))
    for name,keys,fn in [
        ("Odsetek rentownych spółek",["net_income"],lambda:num(r,"net_income")>0),
        ("Odsetek dodatniego CFO",["operating_cash_flow"],lambda:num(r,"operating_cash_flow")>0),
        ("Przejście do straty",["net_income","prior_net_income"],lambda:num(r,"prior_net_income")>0 and num(r,"net_income")<0),
        ("Zysk dodatni i CFO ujemne",["net_income","operating_cash_flow"],lambda:num(r,"net_income")>0 and num(r,"operating_cash_flow")<0),
        ("Wzrost sprzedaży i spadek EBIT",bridge,lambda:num(r,"revenue")>num(r,"prior_revenue") and num(r,"operating_income")<num(r,"prior_operating_income"))]:
        add(name,keys,lambda:float(fn()))
    out["Spółki z danymi"]=1.
    for name,key in [("Pokrycie przychodów","revenue"),("Pokrycie zysku netto","net_income"),("Pokrycie CFO","operating_cash_flow"),("Pokrycie CAPEX","capex")]:
        if complete(r,key):out[name]=1.
    return out

def main(export=EXPORT, docs=ROOT / "docs"):
    firms={r["isin"]:r for r in read(export/"spolki_analityczne.csv")}
    dictionary=list(read(ROOT/"Power BI/Slownik miar.csv"))
    period_counts=Counter((r["period_end"],r["perspective"]) for r in read(export/"analiza_finansowa.csv"))
    fiscal_dates=[dt for (dt,p),n in period_counts.items() if p=="Rok" and dt.endswith("-12-31") and n>=100]
    quarter_dates=[dt for (dt,p),n in period_counts.items() if p=="Kwartał" and dt[5:] in ("03-31","06-30","09-30","12-31") and n>=30]
    fy=max(fiscal_dates,default=CHECKS[0][0]);q=max(quarter_dates,default=CHECKS[1][0])
    checks=((fy,"Rok"),(q,"Kwartał"),(q,"Narastająco"),(q,"Ostatnie 12 miesięcy"))
    qlabel=q[:4]+" Q"+str(int(q[5:7])//3)
    period_labels=(fy[:4]+" FY",qlabel,qlabel+" YTD",qlabel+" TTM")
    names=[r["Nazwa"] for r in dictionary]
    assert len(names)==len(set(names))==71
    history=defaultdict(set);counts=defaultdict(set);rowcounts=defaultdict(int)
    period_values=defaultdict(dict);peer_values=defaultdict(dict)
    identities=Counter();errors=[]
    for r in read(export/"analiza_finansowa.csv"):
        key=(r["period_end"],r["perspective"]);i=r["isin"];f=firms[i]
        values=row_values(r,f["group"])
        for name,parts,result in [
          ("Dekompozycja EBIT",["Wpływ zmiany przychodów na EBIT","Wpływ zmiany marży na EBIT"],"Zmiana EBIT – porównywalna próba"),
          ("Cykl gotówkowy",["DSO","DIO","DPO"],"CCC")]:
            if all(m in values for m in parts+[result]):
                expected=sum(values[m] for m in parts)
                if name=="Cykl gotówkowy":expected-=2*values[parts[-1]]
                identities[name]+=1
                if not isclose(expected,values[result],rel_tol=1e-10,abs_tol=1e-6):
                    errors.append({"identity":name,"period_id":r["period_id"],"expected":expected,"actual":values[result]})
        if "ROE DuPonta" in values and "ROE" in values:
            identities["ROE DuPonta"]+=1
            if not isclose(values["ROE DuPonta"],values["ROE"],rel_tol=1e-10,abs_tol=1e-8):
                errors.append({"identity":"ROE DuPonta","period_id":r["period_id"]})
        for name,value in values.items():
            history[name].add(i);rowcounts[name]+=1;counts[(key,name)].add(i)
        if key in checks:
            period_values[key][i]={**{name:0. for name in ("Pokrycie przychodów","Pokrycie zysku netto","Pokrycie CFO","Pokrycie CAPEX")},**values}
        if "Marża operacyjna" in values:
            peer_values[(key,f["sector"])][i]=values["Marża operacyjna"]
    for (key,sector),peers in peer_values.items():
        name="Mediana branży – marża EBIT"
        for i in [i for i,f in firms.items() if f["sector"]==sector]:
            history[name].add(i);rowcounts[name]+=1;counts[(key,name)].add(i)
            if key in checks and i in period_values[key]:period_values[key][i][name]=median(peers.values())
        ranks={v:j+1 for j,v in enumerate(sorted(set(peers.values()),reverse=True))}
        for i,v in peers.items():
            name="Pozycja w branży – marża EBIT"
            history[name].add(i);rowcounts[name]+=1;counts[(key,name)].add(i)
            if key in checks:period_values[key][i][name]=ranks[v]
    # The market measures use their own natural contexts, not company fiscal year/quarter.
    market=defaultdict(set);market_recent=defaultdict(set);count_quotes=defaultdict(int)
    from common import connect
    with connect() as db:
        last=date.fromisoformat(db.execute("SELECT max(date) FROM quotes WHERE close>0").fetchone()[0])
    month_start=last.replace(day=1).isoformat()
    recent_start=last.replace(month=1,day=1).isoformat()
    market_month_counts=Counter()
    year_quotes={}
    year_events=defaultdict(list)
    for r in read(export/"notowania.csv"):
        if not pos(r,"close"):continue
        i=r["isin"];market["Kurs zamknięcia"].add(i);count_quotes[i]+=1
        if r["date"]==last.isoformat():market_recent["Kurs zamknięcia"].add(i)
        if month_start<=r["date"]<=last.isoformat():market_month_counts[i]+=1
        if recent_start<=r["date"]<=last.isoformat():
            price=(r["date"],num(r,"close"))
            first,final=year_quotes.get(i,(price,price))
            year_quotes[i]=(min(first,price),max(final,price))
    market["Zmiana kursu"]={i for i,n in count_quotes.items() if n>=2}
    market_recent["Zmiana kursu"]={i for i,n in market_month_counts.items() if n>=2}
    for r in read(export/"reakcje_na_raporty.csv"):
        i=r["isin"];recent=r["publication_date"]>=recent_start
        for n in (1,5,20):
            name=f"Zmiana kursu po {n} sesjach"
            if complete(r,f"close_{n}","reference_close") and pos(r,"reference_close"):
                market[name].add(i);rowcounts[name]+=1
                if recent:
                    market_recent[name].add(i)
                    year_events[(i,name)].append((num(r,f"close_{n}")-num(r,"reference_close"))/num(r,"reference_close"))
        for name,m in [("P/E na publikacji rocznej","annual_eps"),("P/BV na publikacji rocznej","book_value_per_share")]:
            if pos(r,m) and pos(r,"valuation_close"):
                market[name].add(i);rowcounts[name]+=1
                if recent:
                    market_recent[name].add(i)
                    year_events[(i,name)].append(num(r,"valuation_close")/num(r,m))
    market_values=defaultdict(dict)
    for i,(first,last_quote) in year_quotes.items():
        market_values[i]["Kurs zamknięcia"]=last_quote[1]
        market_values[i]["Zmiana kursu"]=(last_quote[1]-first[1])/first[1]
    for (i,name),value in year_events.items():market_values[i][name]=median(value)
    (export/"oczekiwane_wyniki_rynku.json").write_text(json.dumps(market_values,ensure_ascii=False),encoding="utf-8")
    market_names={"Kurs zamknięcia","Zmiana kursu","Zmiana kursu po 1 sesjach","Zmiana kursu po 5 sesjach","Zmiana kursu po 20 sesjach","P/E na publikacji rocznej","P/BV na publikacji rocznej"}
    columns=["Miara","Grupa","Spółki – historia",*period_labels,"Rynek – ostatni okres","Status"]
    rows=[]
    for info in dictionary:
        name=info["Nazwa"]
        hist=len(market[name]) if name in market_names else len(history[name])
        row={"Miara":name,"Grupa":info["Grupa"],"Spółki – historia":hist}
        for label,key in zip(columns[3:7],checks):
            row[label]="" if name in market_names else len(counts[(key,name)])
        row[columns[7]]=len(market_recent[name]) if name in market_names else ""
        row["Status"]="Dostępna w historii" if hist else "Brak kompletu danych"
        rows.append(row)
    dest=export/"pokrycie_71_miar.csv"
    with dest.open("w",encoding="utf-8-sig",newline="") as file:
        writer=csv.DictWriter(file,fieldnames=columns,delimiter=";");writer.writeheader();writer.writerows(rows)
    missing=[r["Miara"] for r in rows if not r["Spółki – historia"]]
    report=["# Pokrycie i niezależna weryfikacja 71 miar","","Populacja: 359 spółek. Pokrycie oznacza dostępność wszystkich składników wymaganych do obliczenia wskaźnika dla spółki i okresu. Historyczna dostępność oznacza co najmniej jeden poprawny kontekst każdej spółki.","",
            f"Miary z co najmniej jedną obserwacją historyczną: **{len(rows)-len(missing)}/71**.",
            "","## Wszystkie miary","","| Miara | Spółki w historii | "+" | ".join(period_labels)+" | Rynek |","|---|---:|---:|---:|---:|---:|---:|"]
    for row in rows:
        report.append("| "+" | ".join(str(row[k]) if row[k]!="" else "—" for k in ("Miara",*columns[2:8]))+" |")
    report.extend(["","Myślnik oznacza, że miara należy do innej perspektywy czasowej; liczba 0 oznacza brak pełnych danych.",
                   "","## Kontrole rachunkowe","","| Tożsamość | Obserwacje |","|---|---:|"])
    report.extend(f"| {k} | {v} |" for k,v in sorted(identities.items()))
    report.extend(["",f"Niezgodności: **{len(errors)}**.","","## Weryfikacja w Power BI",
                   "","Wyniki są niezależnymi obliczeniami referencyjnymi Pythona z wyeksportowanych danych. Porównanie z wynikami DAX wymaga załadowanego i odświeżonego modelu. Pliki test_miar_finansowych.dax i test_miar_rynkowych.dax definiują testy odczytowe."])
    (docs/"raport-pokrycia-miar.md").write_text("\n".join(report)+"\n",encoding="utf-8")
    def daxdate(dt):
        return "DATE("+",".join(str(int(x)) for x in dt.split("-"))+")"
    financial_names=[n for n in names if n not in market_names]
    pairs=",\n        ".join(f'"{("_liczba_danych" if n=="Spółki z danymi" else n)}", [{n}]' for n in financial_names)
    query=(
        "// Wyniki dla faktycznych kontekstów finansowych.\nEVALUATE\nFILTER(\nSUMMARIZECOLUMNS(\n"
        "    'Spółki'[ISIN], 'Finanse'[period_end], 'Finanse'[perspective],\n"
        "    FILTER(ALL('Finanse'[period_end], 'Finanse'[perspective]),\n"
        f"      ('Finanse'[period_end]={daxdate(fy)} && 'Finanse'[perspective]=\"Rok\") ||\n"
        f"      ('Finanse'[period_end]={daxdate(q)} && 'Finanse'[perspective] IN {{\"Kwartał\", \"Narastająco\", \"Ostatnie 12 miesięcy\"}})),\n"
        +pairs+"\n), [_liczba_danych] > 0)\nORDER BY 'Finanse'[period_end], 'Finanse'[perspective], 'Spółki'[ISIN]\n"
    )
    (docs/"test_miar_finansowych.dax").write_text(query,encoding="utf-8")
    pairs=",\n    ".join(f'"{n}", [{n}]' for n in names if n in market_names)
    query=("// Kontekst sesji i publikacji od początku roku do ostatniego dnia notowań.\nEVALUATE\nSUMMARIZECOLUMNS(\n"
           "    'Spółki'[ISIN],\n"
           f"    FILTER(ALL('Daty'[Data]), 'Daty'[Data] >= {daxdate(recent_start)} && 'Daty'[Data] <= {daxdate(last.isoformat())}),\n"
           +pairs+"\n)\nORDER BY 'Spółki'[ISIN]\n")
    (docs/"test_miar_rynkowych.dax").write_text(query,encoding="utf-8")

    # Exact independent expected results for every company/period selected for live DAX checks.
    expected=[{"period_end":key[0],"perspective":key[1],"isin":isin,"values":values} for key,companies in period_values.items() for isin,values in companies.items()]
    (export/"oczekiwane_wyniki_miar.json").write_text(json.dumps(expected,ensure_ascii=False),encoding="utf-8")
    (export/"test_tozsamosci_miar.json").write_text(json.dumps({"kontrole":dict(identities),"rozbieżności":errors},ensure_ascii=False,indent=2),encoding="utf-8")
    if errors:raise RuntimeError(f"Niezgodne tożsamości wskaźników: {len(errors)}")
    print("Kontrole tożsamości:",dict(identities),flush=True)
    print("Miary:",len(rows),"z danymi historycznymi:",sum(r["Spółki – historia"]>0 for r in rows),"puste:",[r["Miara"] for r in rows if not r["Spółki – historia"]],flush=True)

if __name__=="__main__":main()
