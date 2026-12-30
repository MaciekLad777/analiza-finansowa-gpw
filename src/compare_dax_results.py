"""Compare read-only DAX Query View exports with independent reference values."""
import argparse
import csv
import json
import math
from datetime import datetime
from pathlib import Path

ROOT=Path(__file__).parent.parent
EXPORT=ROOT/"data/export"

def rows(path):
    with open(path,encoding="utf-8-sig",newline="") as file:
        sample=file.read(4096);file.seek(0)
        dialect=csv.Sniffer().sniff(sample,delimiters=",;\t")
        for r in csv.DictReader(file,dialect=dialect):
            yield {k.split("[")[-1].rstrip("]") if "[" in k else k:v for k,v in r.items()}

def iso(s):
    for form in ("%Y-%m-%d","%Y-%m-%d %H:%M:%S","%d.%m.%Y","%d.%m.%Y %H:%M:%S","%m/%d/%Y %I:%M:%S %p","%m/%d/%Y"):
        try:return datetime.strptime(s,form).date().isoformat()
        except ValueError:pass
    return datetime.fromisoformat(s).date().isoformat()

def value(v):
    if v is None or v.strip() in ("","BLANK","(Blank)","null"):return None
    t=v.strip().replace("\u00a0","").replace(" ","")
    if "," in t and "." not in t:t=t.replace(",",".")
    return float(t)

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--financial",required=True)
    parser.add_argument("--market",required=True)
    a=parser.parse_args()
    financial=json.loads((EXPORT/"oczekiwane_wyniki_miar.json").read_text(encoding="utf-8"))
    expected={(r["isin"],r["period_end"],r["perspective"]):r["values"] for r in financial}
    market=json.loads((EXPORT/"oczekiwane_wyniki_rynku.json").read_text(encoding="utf-8"))
    with (ROOT/"Power BI/Slownik miar.csv").open(encoding="utf-8-sig",newline="") as file:
        dictionary=list(csv.DictReader(file,delimiter=";"))
    market_groups={"Notowania","Reakcja na wyniki","Wycena"}
    financial_names=[r["Nazwa"] for r in dictionary if r["Grupa"] not in market_groups]
    market_names=[r["Nazwa"] for r in dictionary if r["Grupa"] in market_groups]
    checks=0; mismatches=[];missing_keys=set(expected);market_missing=set(market)
    def compare(key,expected_values,actual,names):
        nonlocal checks
        for name in names:
            ev=expected_values.get(name)
            column="_liczba_danych" if name=="Spółki z danymi" else name
            if column not in actual:
                raise ValueError(f"W wyniku DAX brakuje kolumny: {column}")
            raw=actual[column]
            av=value(raw)
            checks+=1
            if (ev is None)!=(av is None) or (ev is not None and av is not None and not math.isclose(ev,av,rel_tol=1e-8,abs_tol=1e-6)):
                mismatches.append({"key":key,"measure":name,"expected":ev,"actual":av})
    for r in rows(a.financial):
        key=(r["ISIN"],iso(r["period_end"]),r["perspective"])
        if key in expected:
            missing_keys.discard(key);compare(key,expected[key],r,financial_names)
    for r in rows(a.market):
        i=r["ISIN"]
        if i in market:
            market_missing.discard(i);compare(i,market[i],r,market_names)
    result={"checks":checks,"mismatches":mismatches,"missing_financial_keys":[list(x) for x in sorted(missing_keys)],
            "missing_market_keys":sorted(market_missing)}
    (EXPORT/"porownanie_dax_z_python.json").write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
    print("Porównane wyniki:",checks,"Rozbieżności:",len(mismatches),"Brakujące rekordy:",len(missing_keys)+len(market_missing))
    if mismatches or missing_keys or market_missing:raise SystemExit(1)

if __name__=="__main__":main()
