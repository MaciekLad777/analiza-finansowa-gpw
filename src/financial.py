from __future__ import annotations

import calendar
import gzip
import hashlib
import io
import json
import re
import time
import unicodedata
import zipfile
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor, ProcessPoolExecutor, wait, FIRST_COMPLETED
from functools import partial
from datetime import date, datetime
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from lxml import etree, html

from common import ROOT, DATA, SEED, GPW, OAM, connect, fetch, init_db, utc_now

# Issuer-verified exceptions to misleading ESPI/OAM form unit headers.
# 11 bit studios FY2025: the published audited financial statements give
# revenue of PLN 141,034,322 and EBIT of PLN 21,893,175, matching the raw cells.
# https://ir.11bitstudios.com/wp-content/uploads/2026/04/Sprawozdanie-finansowe-11-bit-studios-S.A.-za-2025-rok.pdf
VERIFIED_UNIT_OVERRIDES = {
    # Otmuchów FY 2022 standalone: primary columns match the PLN values of
    # contemporaneous GPW:415366; the next columns are explicitly in thousand EUR.
    "OAM:6D65F8E1E5536426C125899F006D0480": ("PLN", 1000),
    # Primary PLN and comparative EUR columns confirmed in the published H1 reports.
    "GPW:359777": ("PLN", 1000),  # Grupa Azoty H1 2020
    "OAM:1C96365F9635407BC12582F8000AF182": ("PLN", 1000),  # Grupa Azoty H1 2018
    "GPW:403314": ("PLN", 1000),  # Lentex H1 2022
    "GPW:403315": ("PLN", 1000),  # Rawlplug H1 2022
    "OAM:6488F9D7867049D3C12588AA002183CA": ("PLN", 1000),
    "GPW:359781": ("PLN", 1000),  # Selvita H1 2020
    "OAM:9CC074DF58E4C946C12585DF001F280E": ("PLN", 1000),
    # KNF archive: verified same-period comparisons and detailed unit headers.
    "GPW:281552": ("PLN", 1000000),
    "GPW:289279": ("PLN", 1000000),
    "GPW:295272": ("PLN", 1000000),
    "GPW:307131": ("PLN", 1000000),
    "GPW:314319": ("PLN", 1000000),
    "GPW:318836": ("PLN", 1000000),
    "GPW:329045": ("PLN", 1000000),
    "OAM:1D4C4E5BCDEB176FC12574810036DBC5": ("PLN", 1),
    "OAM:82812CD949D0DBD6C1257483004966A1": ("PLN", 1),
    "OAM:B3D5A7F9601EDADCC1257CDA001748C3": ("PLN", 1),
    "OAM:FEA0935B32E455D6C1258DE00028A5E3": ("PLN", 1),
    # FERRO FY2024 consolidated form: its first two columns are in thousands of PLN.
    "OAM:88493144FF823B5BC1258C5E005647DE": ("PLN", 1000),
    # Same-period issuer comparisons and explicit presentation units (scale audit).
    "OAM:DEC37CEBF7624F02C1258AEF005D7A4C": ("PLN", 1000),
    "OAM:3FB05FF643189A0BC1258AEF005D711B": ("PLN", 1000),
    "GPW:129844": ("PLN", 1),
    "GPW:130222": ("PLN", 1),
    "GPW:208992": ("PLN", 1),
    "GPW:284255": ("PLN", 1),
    "GPW:302872": ("PLN", 1000000),
    "GPW:371305": ("PLN", 1000000),
    "OAM:1C07435A11F4AD00C1258B09005821AA": ("PLN", 1000000),
    "OAM:8DBFDDDA983D3E97C1258C59005E5099": ("PLN", 1000000),
    "OAM:9AF9C816E04F7BB6C125897A00601198": ("PLN", 1000000),
    "OAM:F7ABB880CB699AAAC125880E006683CE": ("PLN", 1000000),
    "OAM:396AD27497E64DF1C1258C6D00733EE0": ("PLN", 1000000),
    "OAM:C29C2D90E7797AEBC1258C6D001C8795": ("PLN", 1000000),
    "OAM:E45F590F1453EEABC1258DE80014FF0C": ("PLN", 1000000),
    "OAM:1FBCD5C7F82A56F1C1258AD90000D033": ("PLN", 1000000),
    "OAM:72492BD9C40E1782C1258DA200812801": ("PLN", 1000000),
    "OAM:C1180630C9995CFFC1258C3E0000F919": ("PLN", 1000000),
    "OAM:CEAA22F3219832CBC1258832006A613B": ("PLN", 1),
    "OAM:785D064BABB430BEC1258DE20058B545": ("PLN", 1),
    "OAM:F31623D2CE77DD9BC1258C2200782CC7": ("PLN", 1),
    "OAM:03BAE303A23E225FC125899F0072ACB3": ("PLN", 1),
    "OAM:A98D72130299FB05C1258B0A007708E6": ("PLN", 1),
    "OAM:6CF2219E05EFC8B4C1258DE90079F1C9": ("PLN", 1),
    "OAM:9B714AA2FAB6CA51C1258DEF00748B1C": ("PLN", 1),
    # Second-pass verification against the retained comparative columns.
    "GPW:162633": ("PLN", 1),
    "GPW:227958": ("PLN", 1),
    "GPW:251969": ("PLN", 1),
    "GPW:280212": ("PLN", 1),
    "GPW:281720": ("PLN", 1),
    "GPW:328393": ("PLN", 1),
    "GPW:373313": ("PLN", 1),
    "GPW:38832": ("PLN", 1),
    "GPW:41971": ("PLN", 1),
    "GPW:49941": ("PLN", 1),
    "GPW:395771": ("PLN", 1),
    "GPW:398717": ("PLN", 1),
    "GPW:276948": ("PLN", 1),
    "GPW:302443": ("PLN", 1000000),
    "GPW:302444": ("PLN", 1000000),
    "OAM:F7BF758A3F00E4E7C125899F002EEB97": ("PLN", 1),
    "OAM:822FD88B9960C664C1258DE9007A1573": ("PLN", 1),
    "OAM:2E2A0E6EAE060424C1258B0A00231785": ("PLN", 1),
    "OAM:B48835CE56FC0ADEC125899E003186ED": ("PLN", 1000),
    "OAM:4119A381F7248D3DC1258AED0003CF70": ("PLN", 1000000),
    "OAM:4FEFD69527D32641C1258AED0003D671": ("PLN", 1000000),
    "OAM:4E95A92B3BC718FDC125899D005B8CE2": ("PLN", 1000),
    "OAM:EF5F0CEB849D7B6FC125899D005B934E": ("PLN", 1000),
    "OAM:CB12DC4721C850D3C1258C6D001C93E4": ("PLN", 1000000),
    "OAM:DEEF913531BD018CC1258C59005E2E91": ("PLN", 1000000),
    "GPW:252144": ("PLN", 1),
    "GPW:324946": ("PLN", 1000000),
    "GPW:324949": ("PLN", 1000000),
    "GPW:325162": ("PLN", 1000000),
    "GPW:324947": ("PLN", 1000000),
    "GPW:325163": ("PLN", 1000000),
    "OAM:0F6534DCFFF9A4F2C1258833001B1857": ("PLN", 1),
    "OAM:13E60D0E1FBB5056C1258DEF00748EB7": ("PLN", 1),
    "OAM:50F7E14887D81BA7C1258C7A00231F64": ("PLN", 1),
    "OAM:3FAAAEDEEFA62827C1258B0900584A2D": ("PLN", 1000000),
    "OAM:78E3391835A2582AC1258C610015F06B": ("PLN", 1000000),
    "OAM:49BE71BBCB3A59B9C1258DE80014F621": ("PLN", 1000000),
    "OAM:5762D022BA93EF2BC1258C610018C6CE": ("PLN", 1000000),
    "GPW:347750": ("PLN", 1000000),
    "OAM:12F23A087CB63F50C1258DC500801994": ("PLN", 1000000),
    "OAM:DF2623BCFAAEF760C125897A005D1D81": ("PLN", 1000000),
    "OAM:75653A80107FE52AC1258DE600203BC0": ("PLN", 1),
    "OAM:5DBC9820F5234584C1258DC50082E654": ("PLN", 1000000),
    "OAM:00FF4AC528C1CEE8C125880E0066714F": ("PLN", 1000000),




}

# FERRO FY2022 form cover says 10 January, but the audited ESEF
# revenue context covers 1 January–31 December and matches the form amounts.
VERIFIED_PERIOD_START_OVERRIDES = {
    "OAM:E8DC099E9C583FB1C12589820057D733": "2022-01-01",
}

# These ESEF documents carry an incorrect scale on pure PLN monetary facts.
# Per-share, percentage and other nonmonetary units retain their original scale.
VERIFIED_XBRL_SCALE_OVERRIDES = {
    # FY2020 ESEF: form figures and comparative statements establish PLN thousands.
    "OAM:16B5D8B4FA8D5060C125869C0065FEB2": (0, 3),
    "OAM:5A93982B5971BE6DC125869D002AC194": (0, 3),
    "OAM:95E6FE9AF669F6E1C12586A900583A62": (0, 3),
    "OAM:88493144FF823B5BC1258C5E005647DE": (0, 3),  # FERRO consolidated FY2024
    "OAM:08698EEC610A440FC1258C5B005EBE96": (3, 0),  # NPL Nova consolidated FY2024
    "OAM:DEC37CEBF7624F02C1258AEF005D7A4C": (3, 0),  # NPL Nova FY2023
    "OAM:ED27864D0A6964DCC1258AED005A8380": (0, 3),  # FERRO FY2023
    "OAM:E8DC099E9C583FB1C12589820057D733": (0, 3),  # FERRO FY2022
    "OAM:FD2BB03153C31F6BC1258815005D8B8D": (0, 3),  # FERRO FY2021
    "OAM:AE7780A2617C9F5EC1258833001B2FD0": (0, 3),  # Delko
    "OAM:B172424BDC67FF3DC1258B0B0023105B": (0, 3),  # Spyrosoft
    "OAM:5E77C168599CF8D2C125881000231CF7": (0, 3),  # Agora
    "OAM:8FE578C47480EFCBC125880800710A7A": (0, 3),  # Atal

}


# The archived forms below use a period as the thousands separator.
VERIFIED_FORM_GROUPING = {
    # KNF archive: same-period GPW forms confirm period grouping.
    "OAM:0493BAAB6F1916B3C125756E001C6542",
    "OAM:0A1C0CC0B9432483C1257B6D00165F3C",
    "OAM:10C8010301311BEEC1257BD80016EAFC",
    "OAM:1B94DD8C84199154C1257E1C00162953",
    "OAM:1E1D0B025E1B0E04C1257AB7001BE3F6",
    "OAM:41AD09741412AB30C125812400173672",
    "OAM:4EBE741519E2D29DC125816B0010E4DD",
    "OAM:638D5C153CC2444FC1257C8E001B98C0",
    "OAM:7735638D9EB49404C125802000163BBB",
    "OAM:7B3F145A45F01FC5C1257B22001BBECA",
    "OAM:82C478DCF557B94BC1257DEF0030DE6B",
    "OAM:8E5AA63C1995500AC1257893001608D7",
    "OAM:90B5306156D53601C1257E4600163AEA",
    "OAM:9C57009917493217C1257D47001638A1",
    "OAM:B247AA4EDE4483B4C12579B4001B98F2",
    "OAM:B8445EDC8F791728C1258065002DD9EE",
    "OAM:D371C0916EEC3F4CC1257FB00016427C",
    "OAM:E0C45C9874A4A59DC125789300184A8F",
    "GPW:110804", "GPW:111050", "GPW:155077", "GPW:22856",
    "GPW:302922", "GPW:30681", "GPW:375567", "GPW:42747",
    "GPW:43773", "GPW:52380", "GPW:66490", "GPW:76307",
    "GPW:78584", "GPW:90223",
    "GPW:110706", "GPW:87763", "GPW:133054", "GPW:154862", "GPW:158009",
    "GPW:158072", "GPW:153896", "GPW:168267", "GPW:19823", "GPW:228322",
    "GPW:226447", "GPW:302806", "GPW:305785", "GPW:325656", "GPW:372862",
    "GPW:373558", "GPW:203063",
    "GPW:158123", "GPW:180204", "GPW:183467", "GPW:204686", "GPW:328108",
    "GPW:328828", "GPW:351008", "GPW:359841", "GPW:69010", "GPW:145775",
    "GPW:352452", "GPW:179471", "GPW:325391",
    "GPW:154303", "GPW:183594", "GPW:327710", "GPW:351022", "GPW:328412", "GPW:348167",
    "OAM:F5A2BD649703A3A4C1258D50005E4913", "OAM:EFC69156C7452D82C125878F00224159",
    "OAM:8D5FBD203601A141C1258847001EF09A", "OAM:AD8DB6E945C2F9D7C1258C7500589773",
    "OAM:585517117A5C2DD7C1258B0800588513", "OAM:E0C82FA942A96452C12588E500582B9E",
    "OAM:EABC9F4381560E94C125888C005C478B", "OAM:F637933A8E64F20BC12589F700573FCE",
    "OAM:77FD33393FD069B9C1258A510057B471",
}
# Additional documents with repeated grouped monetary values and corroborating
# explicit multi-group notation or the same verified issuer's format.
VERIFIED_FORM_GROUPING.update(
    entry["filing_id"] for entry in json.loads(
        (SEED / "verified_form_grouping.json").read_text(encoding="utf-8")
    )
)
VERIFIED_FORM_COMMA_GROUPING = {
    "GPW:306055", "GPW:106336", "GPW:84789", "GPW:84837", "GPW:73249",
    "GPW:108191", "GPW:112290", "GPW:228273", "GPW:226107", "GPW:302008",
    "GPW:129966", "GPW:249865", "GPW:275776",
}


# Source-specific decisions from the year-over-year investigation. Preserve the
# independent currency and format settings of each verified document.
_YOY_CORRECTIONS = json.loads((SEED / "verified_yoy_corrections.json").read_text(encoding="utf-8"))
for correction in _YOY_CORRECTIONS["forms"]:
    filing_id = correction["filing_id"]
    if correction["separator"] == ".":
        VERIFIED_FORM_GROUPING.add(filing_id)
    elif correction["separator"] == ",":
        VERIFIED_FORM_COMMA_GROUPING.add(filing_id)
    if correction["correct_currency"]:
        VERIFIED_UNIT_OVERRIDES[filing_id] = (correction["correct_currency"], correction["unit_multiplier"])
VERIFIED_EUR_UNIT_OVERRIDES = {
    item["filing_id"]: item["eur_multiplier"] for item in _YOY_CORRECTIONS["forms"]
    if item["eur_multiplier"] is not None
}
VERIFIED_PDF_GROUPING = _YOY_CORRECTIONS["pdf_grouping"]


def grouped_integer(raw, separator):
    compact = re.sub(r"\s", "", raw).replace("−", "-")
    if compact.startswith("(") and compact.endswith(")"):
        compact = "-" + compact[1:-1]
    pattern = rf"[-+]?\d{{1,3}}(?:{re.escape(separator)}\d{{3}})+"
    return float(compact.replace(separator, "")) if re.fullmatch(pattern, compact) else None


def form_number(filing_id, raw, kind, separator_hint=None):
    if kind in ("flow", "stock"):
        separator = "." if filing_id in VERIFIED_FORM_GROUPING else "," if filing_id in VERIFIED_FORM_COMMA_GROUPING else separator_hint
        if separator:
            grouped = grouped_integer(raw, separator)
            if grouped is not None:
                return grouped
            if separator == ",":
                # These verified forms use comma grouping with optional dot decimal.
                compact = raw.strip().replace("−", "-")
                if compact.startswith("(") and compact.endswith(")"):
                    compact = "-" + compact[1:-1]
                if re.fullmatch(r"[-+]?\d{1,3}(?:[\s,]\d{3})+(?:\.\d+)?", compact):
                    return float(re.sub(r"[\s,]", "", compact))
    return number(raw)


def pdf_number(filing_id, raw):
    separator = VERIFIED_PDF_GROUPING.get(filing_id)
    grouped = grouped_integer(raw, separator) if separator else None
    return grouped if grouped is not None else number(raw)


def apply_verified_unit_overrides(db):
    """Apply verified source normalization and format corrections."""
    for filing_id, start in VERIFIED_PERIOD_START_OVERRIDES.items():
        db.execute("UPDATE filings SET period_start=? WHERE id=?", (start, filing_id))
    # Recalculate from retained raw values, so running this migration twice is safe.
    for fid in VERIFIED_FORM_GROUPING | VERIFIED_FORM_COMMA_GROUPING:
        rows = db.execute("""SELECT sheet,row_no,column_no,raw_value,metric_kind,unit_multiplier
            FROM facts WHERE filing_id=? AND metric_kind IN ('flow','stock')""", (fid,)).fetchall()
        for sheet,row,col,raw,kind,multiplier in rows:
            value = form_number(fid, raw, kind)
            if value is not None and multiplier is not None:
                db.execute("""UPDATE facts SET numeric_value=?,value_base=? WHERE
                    filing_id=? AND sheet=? AND row_no=? AND column_no=?""",
                    (value,value*multiplier,fid,sheet,row,col))
    # iXBRL explicitly declares the decimal separator. A dot between groups
    # of three digits is a thousands separator in num-comma-decimal.
    # Original signs are retained in the preexisting normalized numeric value.
    rows = db.execute("""SELECT filing_id,document,ordinal,raw_value,numeric_value,scale
        FROM xbrl_facts WHERE format LIKE '%num-comma-decimal%' AND raw_value LIKE '%.%'
        AND numeric_value IS NOT NULL AND scale IS NOT NULL""").fetchall()
    for fid,document,ordinal,raw,old,scale in rows:
        grouped = grouped_integer(raw, ".")
        if grouped is None:
            continue
        corrected = abs(grouped) * 10**scale * (-1 if old < 0 else 1)
        if corrected != old:
            db.execute("UPDATE xbrl_facts SET numeric_value=? WHERE filing_id=? AND document=? AND ordinal=?",
                       (corrected,fid,document,ordinal))
    for filing_id, (currency, multiplier) in VERIFIED_UNIT_OVERRIDES.items():
        db.execute("UPDATE filings SET currency=?, unit_multiplier=? WHERE id=?",
                   (currency, multiplier, filing_id))
        eur_multiplier = VERIFIED_EUR_UNIT_OVERRIDES.get(filing_id, multiplier)
        db.execute("""UPDATE facts SET currency=CASE WHEN role LIKE '%_eur' THEN 'EUR' ELSE ? END,
                   unit_multiplier=CASE WHEN role LIKE '%_eur' THEN ? ELSE ? END,
                   value_base=numeric_value*(CASE WHEN role LIKE '%_eur' THEN ? ELSE ? END)
                   WHERE filing_id=? AND metric_kind IN ('flow','stock')""",
                   (currency, eur_multiplier, multiplier, eur_multiplier, multiplier, filing_id))
    for filing_id, (reported_scale, verified_scale) in VERIFIED_XBRL_SCALE_OVERRIDES.items():
        db.execute("""UPDATE xbrl_facts SET numeric_value=numeric_value*?,scale=?
                   WHERE filing_id=? AND unit_name='iso4217:PLN' AND scale=?""",
                   (10.0**(verified_scale-reported_scale), verified_scale, filing_id, reported_scale))


    # The PDF statement itself confirms the grouping; notes and source text remain intact.
    for filing_id in VERIFIED_PDF_GROUPING:
        rows = db.execute("""SELECT document,page,row_no,column_no,raw_value,numeric_value
            FROM pdf_statement_rows WHERE filing_id=? AND statement IN ('balance','cash_flow')""",
                          (filing_id,)).fetchall()
        for document, page, row, column, raw, original in rows:
            corrected = pdf_number(filing_id, raw)
            if corrected is not None and corrected != original:
                db.execute("""UPDATE pdf_statement_rows SET numeric_value=? WHERE
                    filing_id=? AND document=? AND page=? AND row_no=? AND column_no=?""",
                    (corrected, filing_id, document, page, row, column))
    # A percentage is never a monetary amount. Keep its original raw cell for audit.
    db.execute("""UPDATE facts SET value_base=NULL WHERE metric_kind IN ('flow','stock')
                  AND value_base IS NOT NULL AND instr(raw_value,'%')>0""")
    # Minority-interests equity is a component, rather than total equity.
    db.execute("""UPDATE facts SET metric='equity_noncontrolling' WHERE metric='equity'
        AND (label LIKE '%niedającym kontroli%' OR label LIKE '%niekontroluj%' OR label LIKE '%mniejszości%')""")


def normalized(text):
    text = text.replace("ł", "l").replace("Ł", "L").replace("_", " ")
    return " ".join("".join(c for c in unicodedata.normalize("NFKD", text.lower())
                           if not unicodedata.combining(c)).split())


def legal_name(text):
    text = normalized(text)
    text = re.sub(r"\bspolka akcyjna\b|\bs\.?\s*a\.?\b|\bse\b", "", text)
    return re.sub(r"[^a-z0-9]", "", text)


def number(text):
    text = str(text).strip().replace("−", "-")
    text = re.sub(r"[\s\u00a0\u202f]", "", text)
    if not text or text in {"-", "–", "—", "n/d", "ND"}: return None
    if text.startswith("(") and text.endswith(")"): text="-"+text[1:-1]
    if not re.fullmatch(r"[-+]?\d[\d.,]*%?", text): return None
    text=text.rstrip("%")
    if "," in text: text=text.replace(".","").replace(",",".")
    try: return float(text)
    except ValueError: return None


# Keep original labels in the fact table. Codes identify only recognized financial concepts.
METRICS = [
    ("eps", "ratio", r"zysk.*na (jedna )?akcje|wynik.*na (jedna )?akcje|strata.*na (jedna )?akcje"),
    ("shares", "count", r"liczba akcji|ilosc akcji|sredniowazona liczba"),
    ("book_value_per_share", "ratio", r"wartosc ksiegowa.*akcje"),
    ("dividend_per_share", "ratio", r"dywidend.*akcje"),
    ("operating_cash_flow", "flow", r"(?:przeplyw|srodki pieniezne).*operacyjn|^dzialalnosc operacyjna$"),
    ("investing_cash_flow", "flow", r"(?:przeplyw|srodki pieniezne).*inwestycyjn|^dzialalnosc inwestycyjna$"),
    ("financing_cash_flow", "flow", r"(?:przeplyw|srodki pieniezne).*finansow|^dzialalnosc finansowa$"),
    ("net_cash_flow", "flow", r"przeplyw.*(?:netto[ ,\-]*razem|netto$|razem|ogolem|lacznie)|zmiana stanu srodkow pienieznych"),
    ("ebitda", "flow", r"\bebitda\b"),
    ("net_income_parent", "flow", r"(?:zysk|strata|wynik).*netto.*(?:akcjonariusz|wlasciciel|jednostk.*dominujac)"),
    ("net_income_noncontrolling", "flow", r"(?:zysk|strata|wynik).*netto.*(?:niekontrolujac|mniejszosci)"),
    ("net_income", "flow", r"(?:zysk|strata|wynik).*netto(?:$|\s*\(|.*(?:okres|ogolem|razem))"),
    ("pretax_income", "flow", r"(?:zysk|strata|wynik).*brutto|(?:zysk|strata|wynik).*przed opodatkowaniem"),
    ("operating_income", "flow", r"(?:zysk|strata|wynik).*operacyjn|\bebit\b"),
    ("gross_profit_sales", "flow", r"(?:zysk|strata|wynik).*sprzedazy"),
    ("other_operating_revenue", "flow", r"^pozostale przychody operacyjne$"),
    ("operating_revenue_total", "flow", r"^(?:suma|razem) przychod(?:ow|y) z dzialalnosci operacyjnej$"),
    ("revenue", "flow", r"przychod.*(?:sprzedaz|umow z klientami|operacyjn)|^przychody$"),
    ("net_interest_income", "flow", r"wynik z tytulu odsetek|przychod.*odsetk"),
    ("insurance_revenue", "flow", r"przychod.*ubezpieczen|skladki przypisane"),
    ("cost_of_sales", "flow", r"koszt wlasny sprzedazy|koszt.*sprzedanych"),
    ("selling_cost", "flow", r"koszty sprzedazy"),
    ("administrative_cost", "flow", r"koszty ogolnego zarzadu|koszty administracyjn"),
    ("depreciation", "flow", r"\bamortyzacja\b"),
    ("capex", "flow", r"naklady inwestycyjne|nabycie rzeczowych aktywow trwalych|zakup rzeczowych aktywow trwalych"),
    ("assets_current", "stock", r"aktywa obrotowe|aktywa krotkoterminowe"),
    ("assets_noncurrent", "stock", r"aktywa trwale|aktywa dlugoterminowe"),
    ("assets", "stock", r"aktywa\s*[,/\- ]*(?:pasywa\s*)?(?:razem|ogolem|calkowite)|suma aktywow|^aktywa$"),
    ("equity_noncontrolling", "stock", r"kapitaly? wlasn.*(?:niedajacym kontroli|niekontrolujac|mniejszosci)"),
    ("equity_parent", "stock", r"kapital wlasny.*(?:akcjonariusz|wlasciciel|jednostk.*dominujac)"),
    ("equity", "stock", r"kapitaly? wlasn"),
    ("liabilities_current", "stock", r"zobowiazania krotkoterminowe"),
    ("liabilities_noncurrent", "stock", r"zobowiazania dlugoterminowe"),
    ("liabilities", "stock", r"zobowiazania.*(?:razem|ogolem|i rezerwy)|^zobowiazania$"),
    ("inventory", "stock", r"\bzapasy\b"),
    ("receivables", "stock", r"naleznosci.*(?:handlowe|dostaw i uslug|krotkoterminowe)"),
    ("payables", "stock", r"zobowiazania.*(?:handlowe|dostaw i uslug)"),
    ("cash", "stock", r"srodki pieniezne.*(?:ekwiwalent|na koniec)|^srodki pieniezne$"),
    ("debt", "stock", r"zadluzenie finansowe|kredyty i pozyczki|dlug netto"),
]
METRICS = [(a,b,re.compile(c)) for a,b,c in METRICS]


def metric(label):
    text=re.sub(r"^[ivxlcdm]+[.)]\s*", "", normalized(label))
    for code,kind,pattern in METRICS:
        if pattern.search(text): return code,kind
    return None,None


def determine_units(text):
    t=normalized(text)
    # Explicit corrections are material, e.g. KGHM's report says millions despite a thousand header.
    explicit=re.search(r"(?:w mln|w milionach)\s+(pln|eur|usd|zl).*?(?:a nie|zamiast)\s+(?:w )?tys",t)
    if explicit: return ("PLN" if explicit[1]=="zl" else explicit[1].upper()),1000000
    # A detailed statement may specify the units more precisely than the form header.
    explicit_dual = re.search(r"\bw\s+(mln\.?|milionach)\s*(pln|zl|usd|gbp|chf)\s+(?:lub|i)\s+(?:w\s+)?(?:mln\.?|milionach)\s*eur\b", t)
    if explicit_dual:
        return ("PLN" if explicit_dual[2] == "zl" else explicit_dual[2].upper()), 1000000
    repeated_millions = re.search(r"\bmln\.?\s*(pln|zl)\s+mln\.?\s*\1\s+mln\.?\s*(?:eur|\1)\b", t)
    if repeated_millions:
        return "PLN", 1000000
    # Issuers may override the standard form header with repeated per-column headings.
    # Example: w tys. PLN ... w mln PLN w mln PLN w mln EUR w mln EUR.
    repeated=re.search(r"\bw\s+(tys\.?|tysiacach|mln\.?|milionach)\s*(pln|eur|usd|zl|gbp|chf)\s+w\s+\1\s*\2\b",t)
    if repeated:
        return ("PLN" if repeated[2]=="zl" else repeated[2].upper()),(1000000 if repeated[1].startswith(("mln","milion")) else 1000)
    dual=re.search(r"\bw\s+(tys\.?|tysiacach|mln\.?|milionach)\s*(pln|usd|zl|gbp|chf)\s*/\s*(?:w\s+)?(?:tys\.?|tysiacach|mln\.?|milionach)\s*eur\b",t)
    if dual:return ("PLN" if dual[2]=="zl" else dual[2].upper()),(1000000 if dual[1].startswith(("mln","milion")) else 1000)
    m=re.search(r"\b(?:w\s+)?(tys\.?|tysiacach|mln\.?|milionach)\s*(pln|eur|usd|zl|gbp|chf)\b",t)
    if m: return ("PLN" if m[2]=="zl" else m[2].upper()),(1000000 if m[1].startswith(("mln","milion")) else 1000)
    return None,None


def iso_range(text):
    return re.findall(r"\b(20\d\d[-.]\d\d[-.]\d\d)\b",text)


def valid_date(value):
    for form in ("%Y-%m-%d","%Y.%m.%d","%d.%m.%Y","%d-%m-%Y"):
        try:return datetime.strptime(value,form).date().isoformat()
        except (ValueError,TypeError):pass
    return None


DATE_PATTERN=r"(?:20\d\d[-.]\d{1,2}[-.]\d{1,2}|\d{1,2}[-.]\d{1,2}[-.]20\d\d)"


def period_ranges(text):
    return re.findall(rf"(?:okres\s+)?od\s*({DATE_PATTERN})\s+do\s*({DATE_PATTERN})",text,re.I)


def infer_period(meta, header):
    ranges=period_ranges(header)
    if ranges:
        meta["period_start"],meta["period_end"]=map(valid_date,ranges[0])
    elif meta.get("fiscal_quarter"):
        # A stock table normally states current period-end and prior financial year-end.
        # Derive the start only from an explicit pair of dates and a plausible quarter length.
        pair=re.search(rf"\bna\s+({DATE_PATTERN})\s+na\s+({DATE_PATTERN})",header,re.I)
        if pair:
            end,previous=map(valid_date,pair.groups())
            if end and previous:
                from datetime import timedelta
                days=(date.fromisoformat(end)-date.fromisoformat(previous)).days
                if 70*meta["fiscal_quarter"]<=days<=110*meta["fiscal_quarter"]:
                    meta["period_end"]=end
                    meta["period_start"]=(date.fromisoformat(previous)+timedelta(days=1)).isoformat()
    if meta.get("fiscal_year") is None and meta.get("period_end"):meta["fiscal_year"]=int(meta["period_end"][:4])
    return meta


def report_meta(text, report_type, publication):
    clean=" ".join(text.split())
    title_match=re.search(r"Nazwa arkusza:\s*STRONA TYTUŁOWA",clean,re.I)
    if title_match:clean=clean[title_match.end():]
    qmatch=re.search(r"\b(QSr|QR|Q)\s*([1-4])\s*/\s*(20\d\d)",clean,re.I)
    year=quarter=None
    if qmatch: quarter,year=int(qmatch[2]),int(qmatch[3])
    elif report_type in ("Półroczny","PSr","P","PS"):
        quarter=2
        m=re.search(r"\b(?:PSr|PS)\s*(?:1\s*/\s*)?/?\s*(20\d\d)",clean,re.I)
        if m: year=int(m[1])
    elif report_type in ("Roczny","SRR","RR","R"):
        quarter=4
        m=re.search(r"\b(?:SRR|RR)\s*(?:/\s*)?(20\d\d)",clean,re.I)
        if m: year=int(m[1])
    # Scope is explicit in the form name/description, never inferred from the issuer's name.
    scope="consolidated" if (qmatch and qmatch[1].lower()=="qsr") or re.search(r"\b(?:QSr|PSr|SRR)\b|skonsolidowany raport (?:kwartalny|polroczny|roczny)",normalized(clean[:9000]),re.I) else None
    if scope is None and (report_type in ("Q","QR","P","PS","RR","R") or
        (qmatch and qmatch[1].lower() in ("q","qr")) or
        re.search(r"raport (?:polroczny (?:sa-)?p|roczny (?:sa-)?r)\s*[/0-9]",normalized(clean[:700]))):
        scope="standalone"
    ranges=period_ranges(clean)
    pstart=pend=None
    if ranges:
        pstart,pend=map(valid_date,ranges[0])
        if year is None and pend: year=int(pend[:4])
    return {"fiscal_year":year,"fiscal_quarter":quarter,"period_start":pstart,"period_end":pend,"scope":scope,
            "title_context":clean[:4500]}


def text_content(element): return " ".join(element.text_content().split())


def row_facts(filing_id, sheet, rows, meta, header):
    currency,multiplier=determine_units(header)
    currency,multiplier=VERIFIED_UNIT_OVERRIDES.get(filing_id,(currency,multiplier))
    scope=meta.get("scope") or "unknown"
    # Two distinct multi-group cell values provide unambiguous formatting evidence.
    groups = {v for _, cells in rows for v in cells.values() if
              re.fullmatch(r"[-+]?\d{1,3}(?:\.\d{3}){2,}", str(v).strip())}
    separator_hint = "." if len(groups) >= 2 else None
    facts=[]
    for row_no, cells in rows:
        entries=sorted(cells.items())
        labels=[(k,v) for k,v in entries if v and re.search(r"[A-Za-ząćęłńóśźżĄĆĘŁŃÓŚŹŻ]",v)
                and len(v)<600 and not re.fullmatch(r"(?:20\d\d[-.]\d\d[-.]\d\d)",v)]
        if not labels: continue
        label_pos,label=labels[0]
        label_n=normalized(label)
        heading=re.sub(r"^[ivxlcdm]+[.)]\s*","",label_n)
        if re.fullmatch(r"(?:wybrane )?(?:dane(?: finansowe)? skonsolidowane|skonsolidowane dane(?: finansowe)?|skonsolidowane sprawozdanie finansowe)",heading):
            scope="consolidated"
            continue
        if re.fullmatch(r"(?:wybrane )?(?:dane(?: finansowe)? jednostkowe|jednostkowe dane(?: finansowe)?|jednostkowe sprawozdanie finansowe)",heading):
            scope="standalone"
            continue
        code,kind=metric(label)
        if not any(form_number(filing_id,v,kind,separator_hint) is not None for k,v in entries if k>label_pos):
            if "dane dotyczace" in label_n and "skonsolidowan" in label_n: scope="consolidated"
            elif "dane dotyczace" in label_n and any(t in label_n for t in ("jednostkow", "informacji finansowej", "sprawozdania finansowego")): scope="standalone"
            continue
        if len(label)>350 or "kwartal" in label_n and "narastajaco" in label_n and "okres" in label_n: continue
        numeric_cells=[(k,v) for k,v in entries if k>label_pos and form_number(filing_id,v,kind,separator_hint) is not None]
        if not numeric_cells:continue
        # Standard ESPI form columns: local current/comparative, EUR current/comparative.
        # Retain exact column numbers and values even where header/units cannot be established.
        for index,(col,raw) in enumerate(numeric_cells):
            val=form_number(filing_id,raw,kind,separator_hint)
            # Use physical offset where columns are consecutive; never silently fill missing current values.
            relative=col-label_pos-1
            role=("current","comparison","current_eur","comparison_eur")[relative] if 0<=relative<=3 else "unknown"
            cur="EUR" if role.endswith("_eur") and currency else currency
            mult=VERIFIED_EUR_UNIT_OVERRIDES.get(filing_id,multiplier) if role.endswith("_eur") else multiplier
            if kind=="ratio": mult=1
            elif kind=="count": cur=None;mult=1000 if "tys" in label_n else 1000000 if "mln" in label_n else 1
            elif kind is None and not code: pass
            base=val*mult if kind is not None and mult is not None and (cur is not None or kind=="count") else None
            if kind in ("flow","stock") and "%" in raw:base=None
            facts.append((filing_id,sheet,row_no,col,label,code,kind,scope,role,cur,mult,raw,val,base))
    return facts,currency,multiplier


def parse_gpw(filing, content):
    doc=html.fromstring(content)
    text=text_content(doc)
    if "Request Rejected" in text or "Access denied" in text: raise ValueError("Serwer odrzucił żądanie")
    # Identify only the official selected-financial-data tables. GPW repeats wrapper and inner tables.
    tables=[]
    for t in doc.xpath("//table"):
        heading=normalized(text_content(t)[:350])
        if not heading.startswith("wybrane dane finansowe"):continue
        direct=t.xpath("./tr|./tbody/tr")
        rows=[]
        for n,tr in enumerate(direct):
            cells={i:text_content(c) for i,c in enumerate(tr.xpath("./td|./th"))}
            if len(cells)>=2: rows.append((n,cells))
        if len(rows)>5: tables.append((t,rows))
    meta=report_meta(text,filing["report_type"],filing["publication_date"])
    facts=[]; currency=multiplier=None
    if tables:
        # Choose the actual innermost rendered table (rather than an enclosing duplicate).
        t,rows=max(tables,key=lambda pair:sum(len(c)>3 for _,c in pair[1]))
        header=text_content(t)
        infer_period(meta,header)
        meta["table_context"]=header[:1800]+"\n"+header[-1800:]
        facts,currency,multiplier=row_facts(filing["id"],"selected",rows,meta,header)
    attachments=list(dict.fromkeys((a.text_content().strip(),a.get("href")) for a in doc.xpath('//a[starts-with(@href,"attachment/")]') if a.text_content().strip()))
    return facts,[],meta,currency,multiplier,sum(".pdf" in n.lower() for n,_ in attachments)


def unpack(data): return gzip.decompress(data) if data.startswith(b"\x1f\x8b") else data


def xml_root(data): return etree.fromstring(data,parser=etree.XMLParser(recover=True,resolve_entities=False,no_network=True,huge_tree=True))


def parse_ixbrl(filing_id, name, data):
    root=xml_root(data)
    if root is None:return []
    contexts={}
    for c in root.xpath('//*[local-name()="context"]'):
        def find(tag):
            v=c.xpath(f'.//*[local-name()="{tag}"]/text()');return v[0] if v else None
        dims=[(x.get("dimension")," ".join(x.itertext())) for x in c.xpath('.//*[local-name()="explicitMember" or local-name()="typedMember"]')]
        contexts[c.get("id")]=(find("startDate"),find("endDate") or find("instant"),json.dumps(dims,ensure_ascii=False))
    units={u.get("id"):" ".join(u.xpath('.//*[local-name()="measure"]/text()')) for u in root.xpath('//*[local-name()="unit"]')}
    facts=[]
    for ordinal,e in enumerate(root.xpath('//*[local-name()="nonFraction"]')):
        raw="".join(e.itertext()).strip(); fmt=e.get("format") or ""; sign=e.get("sign") or ""; scale=e.get("scale")
        unit=e.get("unitRef")
        # Transform only supported numeric formats; preserve every original fact and context.
        val=None
        if "num-dot-decimal" in fmt.lower() or "numdotdecimal" in fmt.lower():
            try:val=float(re.sub(r"[\s,]","",raw))
            except ValueError:pass
        elif "num-zero" in fmt.lower() or "fixed-zero" in fmt.lower():val=0.0
        elif "num-comma-decimal" in fmt.lower():
            grouped = grouped_integer(raw, ".")
            val = grouped if grouped is not None else number(raw)
        elif not fmt or "comma" in fmt.lower() or "numspace" in fmt.lower():val=number(raw)
        try:
            sc=int(scale or 0)
            verified=VERIFIED_XBRL_SCALE_OVERRIDES.get(filing_id)
            if verified and units.get(unit)=="iso4217:PLN" and sc==verified[0]:sc=verified[1]
            if val is not None:val=val*(10**sc)*(-1 if sign=="-" else 1)
        except (ValueError,OverflowError):sc=None;val=None
        ctx=e.get("contextRef");start,end,dims=contexts.get(ctx,(None,None,None));unit=e.get("unitRef")
        facts.append((filing_id,name,ordinal,e.get("name"),ctx,start,end,dims,unit,units.get(unit),raw,val,sc,fmt,e.get("decimals")))
    return facts


def parse_oam(filing, content):
    all_facts=[];ix=[];currency=multiplier=None;meta={"fiscal_year":None,"fiscal_quarter":None,"period_start":None,"period_end":None,"scope":None};pdf=0
    with zipfile.ZipFile(io.BytesIO(content)) as outer:
        for rap in [n for n in outer.namelist() if n.lower().endswith(".rap")]:
            with zipfile.ZipFile(io.BytesIO(unpack(outer.read(rap)))) as inner:
                sheets=[]; title=""
                for n in inner.namelist():
                    if n.startswith("E-forms/") and n.endswith(".zip"):
                        root=xml_root(unpack(inner.read(n)))
                        if root is None:continue
                        desc=root.get("description","")
                        rowmap=defaultdict(dict)
                        for cell in root.xpath('//*[local-name()="cell"]'):
                            value=cell.xpath('./*[local-name()="value"]/text()')
                            if value:
                                rowmap[int(cell.get("positionY","0"))][int(cell.get("positionX","0"))]=value[0].strip()
                        header=" ".join(v for _,row in sorted(rowmap.items()) for _,v in sorted(row.items()))
                        if "strona tytulowa" in normalized(desc):title=header
                        if "wybrane dane finansowe" in normalized(desc):sheets.append((n,sorted(rowmap.items()),header))
                    elif n.startswith("Attachment/") and n.lower().endswith(".pdf"):
                        pdf+=1  # Do not keep or download to disk the large document itself.
                    elif n.startswith("Attachment/") and n.lower().endswith((".xbri",".zip",".xhtml",".html")):
                        payload=unpack(inner.read(n))
                        if payload.startswith(b"PK"):
                            try:
                                with zipfile.ZipFile(io.BytesIO(payload)) as esef:
                                    for fn in esef.namelist():
                                        if fn.lower().endswith((".xhtml",".html")) and "/reports/" in fn.lower():
                                            ix.extend(parse_ixbrl(filing["id"],rap+":"+n+":"+fn,esef.read(fn)))
                            except zipfile.BadZipFile:pass
                        elif n.lower().endswith((".xhtml",".html")) and b"nonFraction" in payload:
                            ix.extend(parse_ixbrl(filing["id"],rap+":"+n,payload))
                meta=report_meta(title+" "+rap,filing["report_type"],filing["publication_date"])
                if meta["fiscal_year"] is None:
                    m=re.search(r"(?:QSr|Q|PSr|PS|SRR|RR|R)_(20\d\d)(?:_([1-4]))?",rap,re.I)
                    if m:meta["fiscal_year"]=int(m[1]);meta["fiscal_quarter"]=int(m[2]) if m[2] else meta["fiscal_quarter"]
                for n,rows,header in sheets:
                    infer_period(meta,header)
                    meta["table_context"]=header[:1800]+"\n"+header[-1800:]
                    facts,currency,multiplier=row_facts(filing["id"],rap+":"+n,rows,meta,header)
                    all_facts.extend(facts)
    return all_facts,ix,meta,currency,multiplier,pdf


def init_filing_catalog():
    init_db()
    records=json.loads((SEED/"espi-index.json").read_text(encoding="utf-8"))
    annual=json.loads((SEED/"oam-annual-index.json").read_text(encoding="utf-8"))
    verified=SEED/"oam-annual-verified.jsonl"
    if verified.exists():
        annual.extend(x["found"] for line in verified.read_text(encoding="utf-8").splitlines()
                      if (x:=json.loads(line)).get("found"))
    with connect() as db:
        insert="INSERT OR IGNORE INTO filings(id,isin,source,publication_date,report_type,title,url,package_url) VALUES(?,?,?,?,?,?,?,?)"
        db.executemany(insert,[("GPW:"+r["id"],r["isin"],"GPW",r["date"],r["type"],r["title"],GPW+"/"+r["link"],None) for r in records])
        db.executemany(insert,[oam_row(r) for r in annual if r.get("isin")])


def oam_row(r):
    q=parse_qs(urlparse(r["package"]).query)
    package=OAM+"/mOAM/"+q["rok"][0]+"/"+q["kat"][0]+"/"+q["plik"][0]
    return ("OAM:"+r["link"].split("/")[-1],r["isin"],"OAM",r["date"],r["type"],r.get("name",""),OAM+"/moam.nsf/"+r["link"],package)


def ingest_one(filing, audit_cache=None, deep_pdf=False):
    try:
        if filing["source"]=="GPW":
            cached=Path(audit_cache)/(filing["id"].split(":")[-1]+".html") if audit_cache else None
            data=cached.read_bytes() if cached and cached.exists() else fetch(filing["url"]).content
            parsed=parse_gpw(filing,data)
        else:
            data=fetch(filing["package_url"],timeout=(10,120)).content
            if not data.startswith(b"PK"): raise ValueError("Pakiet KNF nie jest plikiem ZIP")
            try:
                parsed=parse_oam(filing,data)
            except (zipfile.BadZipFile, gzip.BadGzipFile, EOFError):
                # Three independently audited historical package failures can
                # be recovered without accepting unchecked financial cells.
                from recover_oam_errors import TRUNCATED, BAD_ATTACHMENT, recover
                if filing["id"] not in TRUNCATED and filing["id"] != BAD_ATTACHMENT:
                    raise
                recovered, _ = recover(filing, data)
                return recovered
        digest=hashlib.sha256(data).hexdigest()
        facts,ix,meta,currency,mult,pdfs=parsed
        pdf_result=None
        # A complete dimensionless annual ESEF statement already preserves the
        # individual tagged facts, including issuer extensions. Avoid parsing a
        # redundant PDF attachment from the same package.
        concepts={x[3].split(":")[-1] for x in ix if x[3] and x[7]=="[]" and x[11] is not None}
        structured=filing["report_type"] in ("SRR","RR","Roczny") and {"Assets","Equity","ProfitLoss","CashFlowsFromUsedInOperatingActivities","CashFlowsFromUsedInInvestingActivities","CashFlowsFromUsedInFinancingActivities"}<=concepts
        if deep_pdf and filing["source"]=="OAM" and pdfs and structured:
            pdf_result=([],None,"structured_xbrl")
        elif deep_pdf and filing["source"]=="OAM" and pdfs:
            try:
                from pdf_extract import extract_package_content
                pdf_result=(extract_package_content(filing,data),None)
            except Exception as exc:pdf_result=([],str(exc))
        status="ok" if facts or ix or (pdf_result and pdf_result[0]) else "no_numeric_data"
        return filing, status, None,digest,facts,ix,meta,currency,mult,pdfs,pdf_result
    except Exception as exc:return filing,"error",str(exc),None,[],[],{},None,None,0,None


def store_result(db,result):
    f,status,error,digest,facts,ix,m,cur,mult,pdfs,pdf_result=result
    if status!="error":
        if f["id"] in VERIFIED_PERIOD_START_OVERRIDES:
            m["period_start"] = VERIFIED_PERIOD_START_OVERRIDES[f["id"]]
        db.execute("DELETE FROM facts WHERE filing_id=?",(f["id"],))
        db.execute("DELETE FROM xbrl_facts WHERE filing_id=?",(f["id"],))
        db.executemany("INSERT INTO facts VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",facts)
        db.executemany("INSERT INTO xbrl_facts VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",ix)
        db.execute("INSERT OR REPLACE INTO filing_context VALUES(?,?,?)",(f["id"],m.get("title_context"),m.get("table_context")))
        if pdf_result is not None:
            rows,pdf_error,*pdf_flag=pdf_result
            if not pdf_error:db.execute("DELETE FROM pdf_statement_rows WHERE filing_id=?",(f["id"],))
            db.executemany("INSERT OR REPLACE INTO pdf_statement_rows VALUES(?,?,?,?,?,?,?,?,?,?,?)",rows)
            db.execute("INSERT OR REPLACE INTO pdf_status VALUES(?,?,?,?,?)",(f["id"],"error" if pdf_error else pdf_flag[0] if pdf_flag else "ok" if rows else "no_tables",pdf_error,utc_now(),len(rows)))
    db.execute("""UPDATE filings SET status=?,error=?,attempts=attempts+1,checked_at=?,content_sha256=coalesce(?,content_sha256),
      fiscal_year=coalesce(?,fiscal_year),fiscal_quarter=coalesce(?,fiscal_quarter),period_start=coalesce(?,period_start),
      period_end=coalesce(?,period_end),scope=coalesce(?,scope),currency=coalesce(?,currency),unit_multiplier=coalesce(?,unit_multiplier),
      fact_count=CASE WHEN ?='error' THEN fact_count ELSE ? END,xbrl_count=CASE WHEN ?='error' THEN xbrl_count ELSE ? END,
      pdf_count=CASE WHEN ?='error' THEN pdf_count ELSE ? END WHERE id=?""",
      (status,error,utc_now(),digest,m.get("fiscal_year"),m.get("fiscal_quarter"),m.get("period_start"),m.get("period_end"),m.get("scope"),cur,mult,status,len(facts),status,len(ix),status,pdfs,f["id"]))


def backfill(source="GPW",workers=4,limit=None,audit_cache=None,retry_errors=True,deep_pdf=False):
    init_filing_catalog()
    with connect() as db:
        db.row_factory=__import__('sqlite3').Row
        # The full OAM archive is primarily network-bound once GPW is complete.
        # Keep incremental update concurrency unchanged and use at most six workers.
        if source=="OAM" and deep_pdf and limit is None and not db.execute("SELECT 1 FROM filings WHERE source='GPW' AND status='pending' LIMIT 1").fetchone():
            workers=max(workers,6)
        query="""SELECT * FROM filings f WHERE source=? AND (status='pending' OR
              (? AND status='error' AND attempts<3) OR
              (status IN ('ok','no_numeric_data') AND NOT EXISTS(SELECT 1 FROM filing_context c WHERE c.filing_id=f.id)))
              ORDER BY publication_date DESC,id"""
        if limit:query+=" LIMIT "+str(int(limit))
        todo=[dict(x) for x in db.execute(query,(source,int(retry_errors)))]
    if source=="GPW" and audit_cache:
        # Reuse the documents already downloaded during the preliminary audit before making more requests.
        cache=Path(audit_cache)
        todo.sort(key=lambda x:not (cache/(x["id"].split(":")[-1]+".html")).exists())
    print(f"{source}: {len(todo)} raportów do pobrania",flush=True)
    # Bound memory and database transactions, especially for XBRL annual packages.
    from itertools import islice
    done=0;counts=defaultdict(int)
    executor=ProcessPoolExecutor if source=="OAM" and deep_pdf else ThreadPoolExecutor
    task=partial(ingest_one,audit_cache=audit_cache,deep_pdf=deep_pdf)
    commit_size = 4 if source == "OAM" and deep_pdf and limit is None else 1
    with executor(max_workers=workers) as pool,connect() as db:
        def completed_results():
            remaining = iter(todo)
            in_flight = {pool.submit(task, item) for item in islice(remaining, workers * 4)}
            while in_flight:
                completed, in_flight = wait(in_flight, return_when=FIRST_COMPLETED)
                for future in completed:
                    item = next(remaining, None)
                    if item is not None:
                        in_flight.add(pool.submit(task, item))
                    yield future.result()

        results = completed_results()
        while batch := list(islice(results, commit_size)):
            # Full KNF archive: commit a small group to avoid redundant disk flushes.
            # Uncommitted reports remain in the queue if interrupted.
            with db:
                for result in batch:
                    store_result(db, result)
            for result in batch:
                done += 1
                counts[result[1]] += 1
                if done % 100 == 0 or done == len(todo):
                    print(f"{source}: {done}/{len(todo)} {dict(counts)}", flush=True)


def repair_normalization():
    """Reinterpret retained header evidence after a mapping improvement, without redownloading documents."""
    init_db()
    with connect() as db:
        rows=db.execute("""SELECT f.id,f.report_type,f.publication_date,f.fiscal_year,f.fiscal_quarter,
          f.period_start,f.period_end,f.scope,f.currency,f.unit_multiplier,c.title_context,c.table_context
          FROM filings f JOIN filing_context c ON c.filing_id=f.id WHERE f.status='ok'""").fetchall()
        count=0
        for offset in range(0,len(rows),100):
            with db:
                for fid,typ,pub,year,q,start,end,scope,oldcur,oldmult,title,header in rows[offset:offset+100]:
                    meta=report_meta(title or "",typ,pub)
                    for k,v in (("fiscal_year",year),("fiscal_quarter",q),("period_start",start),("period_end",end),("scope",scope)):
                        if meta.get(k) is None:meta[k]=v
                    infer_period(meta,header or "")
                    if fid in VERIFIED_PERIOD_START_OVERRIDES:
                        meta["period_start"] = VERIFIED_PERIOD_START_OVERRIDES[fid]
                    cur,mult=determine_units(header or "")
                    cur=cur or oldcur;mult=mult or oldmult
                    cur,mult=VERIFIED_UNIT_OVERRIDES.get(fid,(cur,mult))
                    if (cur,mult,meta.get("period_start"),meta.get("period_end"),meta.get("scope"))!=(oldcur,oldmult,start,end,scope):count+=1
                    db.execute("""UPDATE filings SET fiscal_year=?,fiscal_quarter=?,period_start=?,period_end=?,scope=?,currency=?,unit_multiplier=? WHERE id=?""",
                      (meta.get("fiscal_year"),meta.get("fiscal_quarter"),meta.get("period_start"),meta.get("period_end"),meta.get("scope"),cur,mult,fid))
                    if cur and mult:
                        eur_mult=VERIFIED_EUR_UNIT_OVERRIDES.get(fid,mult)
                        db.execute("""UPDATE facts SET currency=CASE WHEN role LIKE '%_eur' THEN 'EUR' ELSE ? END,
                          unit_multiplier=CASE WHEN role LIKE '%_eur' THEN ? ELSE ? END,
                          value_base=CASE WHEN instr(raw_value,'%')>0 THEN NULL ELSE
                            numeric_value*(CASE WHEN role LIKE '%_eur' THEN ? ELSE ? END) END
                          WHERE filing_id=? AND metric_kind IN ('flow','stock')""",(cur,eur_mult,mult,eur_mult,mult,fid))
                    db.execute("UPDATE facts SET value_base=NULL WHERE filing_id=? AND metric_kind IS NULL",(fid,))
                    if meta.get("scope"):
                        db.execute("UPDATE facts SET scope=? WHERE filing_id=? AND scope='unknown'",(meta["scope"],fid))
                    # Older extraction versions sometimes missed the second, explicitly standalone block.
                    # Repair only a document whose retained headings identify both scopes and whose first
                    # operating metric is repeated in a later group. Otherwise keep the ambiguity unresolved.
                    header_n=normalized(header or "")
                    if re.search(r"dane dotyczace.{0,80}skonsolidowanego sprawozdania finansowego",header_n) and re.search(r"dane dotyczace.{0,70}(?:skroconego sprawozdania finansowego|kwartalnej informacji finansowej)",header_n):
                        matches=db.execute("""SELECT sheet,row_no,metric FROM facts WHERE filing_id=? AND role='current' AND scope='consolidated'
                            AND metric IN ('revenue','net_interest_income','insurance_revenue') ORDER BY sheet,row_no""",(fid,)).fetchall()
                        if len(matches)==2 and matches[0][0]==matches[1][0] and matches[0][2]==matches[1][2]:
                            db.execute("UPDATE facts SET scope='standalone' WHERE filing_id=? AND sheet=? AND row_no>=? AND scope='consolidated'",(fid,matches[1][0],matches[1][1]))
        print(f"Ponowna normalizacja: {len(rows)} raportów, {count} zmienionych kontekstów",flush=True)
