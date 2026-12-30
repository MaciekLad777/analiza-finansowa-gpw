"""Audit the exported analytical snapshot, including independent accounting identities."""
import csv
import json
from collections import Counter
from datetime import date, timedelta
from pathlib import Path
from statistics import median

from analytics import FLOW, METRICS
ROOT=Path(__file__).parent.parent
EXPORT=ROOT/"data/export"

def read(name, export=EXPORT):
    with (export/name).open(encoding="utf-8-sig",newline="") as file:
        return list(csv.DictReader(file,delimiter=";"))

def main(export=EXPORT, docs=ROOT / "docs"):
    records=read("analiza_finansowa.csv", export)
    firms={r["isin"]:r for r in read("spolki_analityczne.csv", export)}
    trace=read("pochodzenie_danych.csv", export)
    period_ids={r["period_id"]:r for r in records}
    unique={(r["isin"],r["perspective"],r["period_end"]) for r in records}
    assert len(records)==len(period_ids)==len(unique),"Nieunikalny klucz okresu"
    assert all(r["isin"] in firms for r in records),"Brak klucza wymiaru spółek"
    assert all(r["period_id"] in period_ids for r in trace),"Osierocony klucz pochodzenia"
    index={(r["isin"],r["scope"],r["currency"],r["perspective"],r["period_end"]):r for r in records}
    checked=0
    mismatches=[]
    examples=[]
    for r in records:
        if r["perspective"]!="Kwartał" or r["fiscal_quarter"]=="1":continue
        prior_end=(date.fromisoformat(r["period_start"])-timedelta(days=1)).isoformat()
        key=(r["isin"],r["scope"],r["currency"],"Narastająco")
        before=index.get((*key,prior_end))
        after=index.get((*key,r["period_end"]))
        if not before or not after or before["period_start"]!=after["period_start"]:continue
        for metric in FLOW:
            if not all(x[metric] for x in (before,after,r)):continue
            older,newer,quarter=map(float,(before[metric],after[metric],r[metric]))
            if abs((newer-older)-quarter)>max(0.01,abs(quarter)*1e-10):
                mismatches.append({"period_id":r["period_id"],"metric":metric,"residual":newer-older-quarter})
            else:
                checked+=1
                if metric=="revenue" and r["period_end"]=="2026-09-30" and len(examples)<5:
                    examples.append({"spółka":firms[r["isin"]]["symbol"],"ISIN":r["isin"],"waluta":r["currency"],"kwartał":r["period_end"],"YTD_poprzedni":older,"YTD_bieżący":newer,"kwartał_obliczony":quarter,
                                     "period_id":r["period_id"]})
    checks={"liczba_okresów":len(records),"spółki":len(set(r["isin"] for r in records)),"unikalne_id":len(period_ids),
            "unikalny_kontekst":len(unique),"wiersze_pochodzenia":len(trace),"kontrole_równości_kwartałów":checked,
            "rozbieżności_kwartałów":len(mismatches),"publikacje_z_kursem":len(read("reakcje_na_raporty.csv", export))}
    coverage=[]
    for end, perspective in [("2025-12-31","Rok"),("2026-09-30","Kwartał"),("2026-09-30","Narastająco"),("2026-09-30","Ostatnie 12 miesięcy")]:
        relevant=[r for r in records if r["period_end"]==end and r["perspective"]==perspective]
        row={"period_end":end,"perspective":perspective,"companies":len(relevant)}
        row.update({m:sum(bool(r[m]) for r in relevant) for m in METRICS})
        coverage.append(row)
    result={"kontrole":checks,"pokrycie":coverage,"przykłady_rekonstrukcji":examples,"rozbieżności":mismatches[:100],
            "audyt":json.loads((export/"audyt_analityki.json").read_text(encoding="utf-8"))}
    dest=export/"wynik_walidacji.json"
    dest.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
    lines=["# Raport jakości danych","",
        "Raport generowany automatycznie po eksporcie warstwy analitycznej.","",
        "## Kontrole techniczne","","| Kontrola | Wynik |","|---|---:|"]
    labels={"liczba_okresów":"Rekordy okresów","spółki":"Spółki z danymi analitycznymi","unikalne_id":"Unikalne klucze okresu",
            "unikalny_kontekst":"Unikalne konteksty spółka, okres, perspektywa","wiersze_pochodzenia":"Wiersze śladu pochodzenia",
            "kontrole_równości_kwartałów":"Zgodne tożsamości YTD","rozbieżności_kwartałów":"Niezgodne tożsamości YTD","publikacje_z_kursem":"Publikacje z kursem referencyjnym"}
    lines.extend(f"| {labels[k]} | {v:,} |".replace(","," ") for k,v in checks.items())
    lines.extend(["","## Pokrycie wybranych okresów","","| Okres | Perspektywa | Spółki | Przychody | EBIT | Zysk netto | CFO | EBITDA | CAPEX |",
                  "|---|---|---:|---:|---:|---:|---:|---:|---:|"])
    lines.extend("| "+" | ".join(str(r[k]) for k in ("period_end","perspective","companies","revenue","operating_income","net_income","operating_cash_flow","ebitda","capex"))+" |" for r in coverage)
    lines.extend(["","Każda kolumna pokazuje spółki, dla których wystąpiła dana pozycja w danym okresie. Pokrycie wskaźników złożonych wymaga jednoczesnej obecności wszystkich składników.",
                  "","## Przykład rekonstrukcji na danych rzeczywistych","","| Spółka | Waluta | YTD poprzedni | YTD bieżący | Kwartał |","|---|---|---:|---:|---:|"])
    for r in examples:
        lines.append("| "+" | ".join([r["spółka"],r["waluta"]]+[f"{r[k]:,.2f}".replace(","," ") for k in ("YTD_poprzedni","YTD_bieżący","kwartał_obliczony")])+" |")
    lines.extend(["","Klucze okresów, dokładne wartości i identyfikatory źródeł są dostępne w plikach audytowych.",
                  "","## Wynik kontroli","", "Tożsamości kwartalne są sprawdzane niezależnie na wspólnych okresach, walutach i zakresach. Brak rozbieżności oznacza zgodność tych równości w dostępnej próbie; nie potwierdza pełnego pokrycia sprawozdań."])
    (docs/"raport-jakosci.md").write_text("\n".join(lines)+"\n",encoding="utf-8")
    print(json.dumps(checks,ensure_ascii=False),flush=True)
    if mismatches:
        raise RuntimeError(f"{len(mismatches)} niezgodnych rekonstrukcji kwartału; szczegóły w {dest}")

if __name__=="__main__":main()
