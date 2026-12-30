from __future__ import annotations

import json
import math
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone, timedelta
from zoneinfo import ZoneInfo

import xlrd

from common import GPW, connect, fetch, init_db, utc_now

WARSAW = ZoneInfo("Europe/Warsaw")


def positive(value):
    if value is None or value == "":
        return None
    value = float(value)
    return value if math.isfinite(value) and value > 0 else None


def chart_rows(item):
    isin = item["isin"]
    rows = {}
    for data in item.get("data", []):
        date = datetime.fromtimestamp(int(data["t"]), timezone.utc).astimezone(WARSAW).date().isoformat()
        o, h, l, c = [positive(data.get(k)) for k in ("o", "h", "l", "c")]
        v = data.get("v")
        volume = int(v) if v is not None and float(v) >= 0 else None
        if all(x is None for x in (o,h,l,c)) and not volume:
            continue
        quality = "complete" if all(x is not None for x in (o,h,l,c)) else "partial"
        if c and h and l and not l <= c <= h:
            quality = "inconsistent_ohlc"
        rows[date] = (isin,date,o,h,l,c,volume,"GPW_ARCH",None,quality)
    return list(rows.values())


def get_batch(group):
    req = [{"isin":i,"mode":"ARCH","from":None,"to":None} for i in group]
    try:
        response = fetch(GPW+"/chart-json.php", params={"req":json.dumps(req,separators=(",",":")),
                         "t":int(time.time()*1000)})
        payload = response.json()
        if not isinstance(payload,list): raise ValueError("Nieprawidłowa odpowiedź wykresu")
        matches = {x.get("isin"):x for x in payload}
        return [(i, chart_rows(matches[i]), None) if i in matches and "data" in matches[i]
                else (i, [], "Brak serii w odpowiedzi") for i in group]
    except Exception as exc:
        if len(group) > 1:
            left = len(group)//2
            return get_batch(group[:left]) + get_batch(group[left:])
        return [(group[0], [], str(exc))]


def save_prices(db, rows):
    db.executemany("""INSERT INTO quotes VALUES (?,?,?,?,?,?,?,?,?,?)
      ON CONFLICT(isin,date) DO UPDATE SET
      open=excluded.open,high=excluded.high,low=excluded.low,close=excluded.close,
      volume=excluded.volume,source=excluded.source,currency=excluded.currency,quality=excluded.quality
      WHERE quotes.source!='GPW_XLS' OR excluded.source='GPW_XLS'""", rows)


def backfill(workers=3, retry_all=False):
    init_db()
    with connect() as db:
        ids = [r[0] for r in db.execute("""SELECT c.isin FROM companies c LEFT JOIN quote_status s
             ON s.isin=c.isin WHERE ? OR s.status IS NULL OR s.status!='ok' ORDER BY c.isin""", (int(retry_all),))]
    groups=[ids[i:i+5] for i in range(0,len(ids),5)]
    done=0
    with ThreadPoolExecutor(max_workers=workers) as pool, connect() as db:
        for result in pool.map(get_batch,groups):
            with db:
                for isin, rows, error in result:
                    save_prices(db,rows)
                    count,first,last=db.execute("SELECT count(*),min(date),max(date) FROM quotes WHERE isin=?",(isin,)).fetchone()
                    status="ok" if rows and not error else "empty" if not error else "error"
                    db.execute("INSERT OR REPLACE INTO quote_status VALUES (?,?,?,?,?,?,?)",
                               (isin,status,error,utc_now(),count,first,last))
            done+=len(result)
            if done%25==0 or done==len(ids): print(f"Notowania: {done}/{len(ids)}",flush=True)


def refresh_daily(days=10, *, strict=False):
    """GPW's official archives contain unadjusted daily quotes and currency."""
    init_db()
    today=datetime.now(WARSAW).date()
    sessions=0
    with connect() as db:
        ids={r[0] for r in db.execute("SELECT isin FROM companies")}
        for delta in range(1,days+1):
            date=(today-timedelta(days=delta))
            if date.weekday()>=5: continue
            try:
                response=fetch(GPW+"/archiwum-notowan",params={"fetch":1,"type":10,"instrument":"","date":date.isoformat()})
                if not response.content.startswith(bytes.fromhex("D0CF11E0")):
                    print(f"Brak pliku XLS dla {date}",flush=True); continue
                sheet=xlrd.open_workbook(file_contents=response.content).sheet_by_index(0)
                headers=sheet.row_values(0)
                columns={str(h).strip():i for i,h in enumerate(headers)}
                rows=[]
                for n in range(1,sheet.nrows):
                    line=sheet.row_values(n)
                    if line[columns["ISIN"]] not in ids: continue
                    isin=line[columns["ISIN"]]
                    # Preserve the date supplied by the exchange, never label a holiday with another session.
                    if str(line[columns["Data"]])!=date.isoformat(): continue
                    o,h,l,c=[positive(line[columns[k]]) for k in ("Kurs otwarcia","Kurs max","Kurs min","Kurs zamknięcia")]
                    v=line[columns["Wolumen"]]
                    rows.append((isin,date.isoformat(),o,h,l,c,int(v) if isinstance(v,(int,float)) else None,
                                 "GPW_XLS",str(line[columns["Waluta"]]),"complete" if all(x is not None for x in (o,h,l,c)) else "partial"))
                if not rows:
                    raise ValueError(f"XLS bez rekordów dla daty {date}")
                with db: save_prices(db,rows)
                sessions+=1
                print(f"Sesja {date}: {len(rows)}",flush=True)
            except Exception as exc:
                print(f"Sesja {date}: {exc}",flush=True)
                if strict: raise
    if strict and days>=7 and not sessions:
        raise RuntimeError("Nie pobrano żadnej sesji GPW w oknie aktualizacji")
