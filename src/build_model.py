"""Generate the reviewable, local Power BI semantic model from the analytical export schema."""
from pathlib import Path
import json
from uuid import uuid5,NAMESPACE_URL
from analytics import METRICS, STOCK

ROOT=Path(__file__).parent.parent.resolve()
PROJECT=ROOT/"Power BI"
NAME="Analiza finansowa GPW"
MODEL=PROJECT/(NAME+".SemanticModel")
DEFINITION=MODEL/"definition"
TABLES=DEFINITION/"tables"
TABLES.mkdir(parents=True,exist_ok=True)
def write(path,text):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(text,encoding="utf-8")
def js(path,obj):write(path,json.dumps(obj,ensure_ascii=False,indent=2))
def quoted(name):return "'"+name.replace("'","''")+"'"
def col(m):return "'Finanse'["+m+"]"
def complete(*metrics):return " && ".join("NOT ISBLANK("+col(m)+")" for m in metrics)
guard="HASONEVALUE('Finanse'[perspective]) && HASONEVALUE('Finanse'[period_end])"
measures=[]
def measure(name,expression,description,folder,fmt="#,0.00"):
    measures.append((name,expression,description,folder,fmt))
def ratio(name,numerator,denominator,required,folder,description,fmt="0.0%",condition=""):
    valid=complete(*required)+" && ("+denominator+") > 0"
    if folder in ("Płynność","Kapitał obrotowy","Rentowność","Finansowanie") and name not in ("Ogólne zadłużenie","Udział kapitału własnego"):
        valid+=" && RELATED('Spółki'[Grupa działalności]) <> \"Finanse\""
    if condition:valid+=" && "+condition
    expr=f"IF({guard}, MEDIANX(FILTER('Finanse', {valid}), DIVIDE({numerator}, {denominator})))"
    measure(name,expr,description+" Mediana wartości spółek w bieżącym okresie.",folder,fmt)
def amount(name,formula,required,folder,description):
    expr=f"IF({guard} && HASONEVALUE('Finanse'[currency]), SUMX(FILTER('Finanse', {complete(*required)}), {formula}))"
    measure(name,expr,description+" Suma dla jednej waluty i okresu.",folder,"#,0")
def avg(m):return f"DIVIDE({col(m)} + {col('opening_'+m)}, 2)"
def pct_change(name,m):
    ratio(name,col(m)+" - "+col("prior_"+m),col("prior_"+m),[m,"prior_"+m],"Wyniki","Zmiana względem odpowiadającego okresu poprzedniego roku.")
for name,m in [("Przychody","revenue"),("EBIT","operating_income"),("Zysk netto","net_income"),("Zysk netto jednostki dominującej","net_income_parent"),("Zysk przed opodatkowaniem","pretax_income"),
               ("Aktywa","assets"),("Aktywa obrotowe","assets_current"),("Aktywa trwałe","assets_noncurrent"),("Kapitał własny","equity"),("Zobowiązania","liabilities"),("Zobowiązania krótkoterminowe","liabilities_current"),
               ("Zobowiązania długoterminowe","liabilities_noncurrent"),("Środki pieniężne","cash"),("Zapasy","inventory"),("CFO","operating_cash_flow"),("CFI","investing_cash_flow"),("CFF","financing_cash_flow")]:
    amount(name,col(m),[m],"Sprawozdania finansowe","Wartość źródłowa po normalizacji okresu.")
amount("Wynik EBITDA",col("ebitda"),["ebitda"],"Sprawozdania finansowe","Raportowana EBITDA.")
for name,m in [("Dynamika przychodów r/r","revenue"),("Dynamika EBIT r/r","operating_income"),("Dynamika zysku netto r/r","net_income")]:pct_change(name,m)
for name,m in [("Marża operacyjna","operating_income"),("Marża netto","net_income"),("Marża EBITDA","ebitda"),("Marża przepływów operacyjnych","operating_cash_flow")]:
    ratio(name,col(m),col("revenue"),[m,"revenue"],"Rentowność","Wynik podzielony przez przychody.")
for name,base in [("ROA","assets"),("ROE","equity")]:
    ratio(name,col("net_income"),avg(base),["net_income",base,"opening_"+base],"Efektywność kapitału","Zysk netto podzielony przez średnią otwarcia i zamknięcia.",condition=col(base)+">0 && "+col("opening_"+base)+">0")
ratio("Rotacja aktywów",col("revenue"),avg("assets"),["revenue","assets","opening_assets"],"Efektywność kapitału","Przychody do średnich aktywów.","0.00")
ratio("Mnożnik kapitałowy",avg("assets"),avg("equity"),["assets","opening_assets","equity","opening_equity"],"Efektywność kapitału","Średnie aktywa do średniego kapitału.","0.00",col("equity")+">0 && "+col("opening_equity")+">0")
# Common-sample DuPont identity. Independent medians must not be multiplied.
dupont_req=["net_income","revenue","assets","opening_assets","equity","opening_equity"]
dupont_valid=complete(*dupont_req)+" && "+col("revenue")+">0 && "+col("assets")+">0 && "+col("opening_assets")+">0 && "+col("equity")+">0 && "+col("opening_equity")+">0"
dupont=f"DIVIDE({col('net_income')},{col('revenue')})*DIVIDE({col('revenue')},{avg('assets')})*DIVIDE({avg('assets')},{avg('equity')})"
measure("ROE DuPonta",f"IF({guard}, MEDIANX(FILTER('Finanse', {dupont_valid}), {dupont}))","Marża netto razy rotacja aktywów razy mnożnik kapitałowy, liczona na wspólnej próbie.","Efektywność kapitału","0.0%")
measure("Mediana branży – marża EBIT","VAR _branch = SELECTEDVALUE('Spółki'[Branża]) RETURN IF(NOT ISBLANK(_branch), CALCULATE([Marża operacyjna], FILTER(ALL('Spółki'), 'Spółki'[Branża] = _branch)))","Mediana branży w identycznym okresie i perspektywie.","Porównanie branżowe","0.0%")
measure("Pozycja w branży – marża EBIT","VAR _branch = SELECTEDVALUE('Spółki'[Branża]) VAR _value = [Marża operacyjna] VAR _peers = FILTER(ALL('Spółki'), 'Spółki'[Branża] = _branch && NOT ISBLANK(CALCULATE([Marża operacyjna]))) RETURN IF(HASONEVALUE('Spółki'[ISIN]) && NOT ISBLANK(_value), RANKX(_peers, CALCULATE([Marża operacyjna]), _value, DESC, DENSE))","Pozycja spółki według marży operacyjnej w branży.","Porównanie branżowe","0")
# Exact operating profit bridge, using matched companies and same prior-period sales denominator.
bridge=["revenue","operating_income","prior_revenue","prior_operating_income"]
bridge_filter=complete(*bridge)+" && "+col("prior_revenue")+">0 && "+col("revenue")+">0"
revenue_effect=f"({col('revenue')}-{col('prior_revenue')})*DIVIDE({col('prior_operating_income')},{col('prior_revenue')})"
margin_effect=f"{col('revenue')}*(DIVIDE({col('operating_income')},{col('revenue')})-DIVIDE({col('prior_operating_income')},{col('prior_revenue')}))"
for name,expr in [("Wpływ zmiany przychodów na EBIT",revenue_effect),("Wpływ zmiany marży na EBIT",margin_effect),("Zmiana EBIT – porównywalna próba",col("operating_income")+"-"+col("prior_operating_income"))]:
    measure(name,f"IF({guard} && HASONEVALUE('Finanse'[currency]), SUMX(FILTER('Finanse', {bridge_filter}), {expr}))","Dekompozycja arytmetyczna na identycznej próbie spółek.","Dekompozycja EBIT","#,0")
for name,n,d,req in [("Current Ratio",col("assets_current"),col("liabilities_current"),["assets_current","liabilities_current"]),
                    ("Quick Ratio",col("assets_current")+"-"+col("inventory"),col("liabilities_current"),["assets_current","inventory","liabilities_current"]),
                    ("Cash Ratio",col("cash"),col("liabilities_current"),["cash","liabilities_current"])]:
    ratio(name,n,d,req,"Płynność","Relacja pozycji aktywów do zobowiązań krótkoterminowych.","0.00")
amount("Kapitał obrotowy netto",col("assets_current")+"-"+col("liabilities_current"),["assets_current","liabilities_current"],"Płynność","Aktywa obrotowe minus zobowiązania krótkoterminowe.")
for name,m,denominator in [("DSO","trade_receivables","revenue"),("DIO","inventory","cost_of_sales"),("DPO","trade_payables","cost_of_sales")]:
    ratio(name,avg(m)+" * "+col("days"),col(denominator) if denominator=="revenue" else "ABS("+col(denominator)+")",[m,"opening_"+m,denominator],"Kapitał obrotowy","Średni stan razy liczba dni okresu; dla DPO koszt sprzedaży jest przybliżeniem zakupów.","0.0")
req=["trade_receivables","opening_trade_receivables","inventory","opening_inventory","trade_payables","opening_trade_payables","revenue","cost_of_sales"]
ccc=f"(DIVIDE({avg('trade_receivables')},{col('revenue')}) + DIVIDE({avg('inventory')}-{avg('trade_payables')},ABS({col('cost_of_sales')})))*{col('days')}"
measure("CCC",f"IF({guard}, MEDIANX(FILTER('Finanse', {complete(*req)} && {col('revenue')}>0 && ABS({col('cost_of_sales')})>0 && RELATED('Spółki'[Grupa działalności]) <> \"Finanse\"), {ccc}))","Cykl konwersji gotówki liczony na wspólnej próbie; DPO na podstawie kosztu sprzedaży.","Kapitał obrotowy","0.0")
ratio("Ogólne zadłużenie",col("liabilities"),col("assets"),["liabilities","assets"],"Finansowanie","Zobowiązania ogółem do aktywów.")
ratio("Udział kapitału własnego",col("equity"),col("assets"),["equity","assets"],"Finansowanie","Kapitał własny do aktywów.")
debt=col("borrowings_current")+"+"+col("borrowings_noncurrent")
debt_req=["borrowings_current","borrowings_noncurrent"]
amount("Dług finansowy – kredyty i pożyczki",debt,debt_req,"Finansowanie","Suma bieżących i długoterminowych pożyczek i kredytów o jednoznacznych tagach IFRS.")
amount("Dług netto",debt+"-"+col("cash"),debt_req+["cash"],"Finansowanie","Dług finansowy w zakresie kredytów i pożyczek pomniejszony o gotówkę.")
ratio("Debt to Equity",debt,col("equity"),debt_req+["equity"],"Finansowanie","Dług finansowy w zakresie kredytów i pożyczek do kapitału.","0.00")
ratio("Net Debt / EBITDA",debt+"-"+col("cash"),col("ebitda"),debt_req+["cash","ebitda"],"Finansowanie","Dług netto do EBITDA, wyłącznie FY/TTM.","0.00",col("perspective")+' IN {"Rok","Ostatnie 12 miesięcy"}')
ratio("Pokrycie odsetek",col("operating_income"),"ABS("+col("interest_expense")+")",["operating_income","interest_expense"],"Finansowanie","EBIT do kosztów odsetkowych.","0.00")
amount("Nakłady inwestycyjne (CAPEX)","ABS("+col("capex")+")",["capex"],"Gotówka i inwestycje","Płatności za nabycie długoterminowych aktywów o ścisłej definicji XBRL.")
amount("FCF",col("operating_cash_flow")+"-ABS("+col("capex")+")",["operating_cash_flow","capex"],"Gotówka i inwestycje","CFO minus pieniężne nakłady inwestycyjne.")
ratio("Cash Conversion Ratio",col("operating_cash_flow"),col("net_income"),["operating_cash_flow","net_income"],"Gotówka i inwestycje","CFO do dodatniego zysku netto.","0.00")
ratio("Intensywność inwestycji","ABS("+col("capex")+")",col("revenue"),["capex","revenue"],"Gotówka i inwestycje","Nakłady pieniężne do przychodów.")
for name,cond,req in [
 ("Odsetek rentownych spółek",col("net_income")+">0",["net_income"]),
 ("Odsetek dodatniego CFO",col("operating_cash_flow")+">0",["operating_cash_flow"]),
 ("Przejście do straty",col("prior_net_income")+">0 && "+col("net_income")+"<0",["net_income","prior_net_income"]),
 ("Zysk dodatni i CFO ujemne",col("net_income")+">0 && "+col("operating_cash_flow")+"<0",["net_income","operating_cash_flow"]),
 ("Wzrost sprzedaży i spadek EBIT",col("revenue")+">"+col("prior_revenue")+" && "+col("operating_income")+"<"+col("prior_operating_income"),bridge)]:
    a=complete(*req)
    measure(name,f"IF({guard}, DIVIDE(COALESCE(COUNTROWS(FILTER('Finanse', {a} && {cond})), 0), COUNTROWS(FILTER('Finanse', {a}))))","Udział wśród spółek z kompletem wymaganych pozycji.","Monitor zmian","0.0%")
measure("Spółki z danymi",f"IF({guard}, DISTINCTCOUNT('Finanse'[isin]))","Liczba spółek w wybranym okresie.","Pokrycie","#,0")
for name,m in [("Pokrycie przychodów","revenue"),("Pokrycie zysku netto","net_income"),("Pokrycie CFO","operating_cash_flow"),("Pokrycie CAPEX","capex")]:
    measure(name,f"IF({guard}, DIVIDE(COALESCE(CALCULATE(DISTINCTCOUNT('Finanse'[isin]), NOT ISBLANK('Finanse'[{m}])), 0), COUNTROWS('Spółki')))","Udział w populacji wybranych spółek.","Pokrycie","0.0%")

def table(name,filename,fields,table_measures=()):
    names=[label.casefold() for _,_,_,label in fields]+[m[0].casefold() for m in table_measures]
    assert len(set(names))==len(names),f"Kolizja nazw w {name}"
    lines=["table "+quoted(name),""]
    for title,expression,description,folder,fmt in table_measures:
        lines.extend(["\t/// "+description,"\tmeasure "+quoted(title)+" = "+expression,
                      "\t\tformatString: "+fmt,"\t\tdisplayFolder: "+folder,""])
    for field,dtype,visible,label in fields:
        lines.extend(["\tcolumn "+quoted(label),"\t\tdataType: "+dtype,
                      "\t\tsourceColumn: "+field,"\t\tsummarizeBy: none"])
        if not visible:lines.append("\t\tisHidden")
        lines.append("")
    types={"string":"type text","double":"type number","int64":"Int64.Type","dateTime":"type date"}
    casts=", ".join('{"'+f+'", '+types[t]+'}' for f,t,_,_ in fields)
    # Select explicitly named source columns to avoid accidental schema drift.
    cols=", ".join('"'+f+'"' for f,_,_,_ in fields)
    lines += ["\tpartition "+quoted(name)+" = m","\t\tmode: import","\t\tsource =",
              "\t\t\tlet",f'\t\t\t    Source = Csv.Document(File.Contents(#"Folder danych" & "/{filename}"), [Delimiter=";", Encoding=65001, QuoteStyle=QuoteStyle.Csv]),',
              '\t\t\t    Headers = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),',
              f'\t\t\t    Selected = Table.SelectColumns(Headers, {{{cols}}}),',
              '\t\t\t    Nulls = Table.ReplaceValue(Selected, "", null, Replacer.ReplaceValue, Table.ColumnNames(Selected)),',
              f'\t\t\t    Typed = Table.TransformColumnTypes(Nulls, {{{casts}}}, "en-US")',
              '\t\t\tin Typed']
    write(TABLES/(name+".tmdl"),"\n".join(lines)+"\n")

fin_fields=[(m,"string",m in ("scope","currency","perspective"),m) for m in ("period_id","isin","scope","currency","perspective")]
fin_fields += [(m,"dateTime",True,m) for m in ("period_start","period_end")]
fin_fields += [(m,"int64",True,m) for m in ("days","fiscal_quarter")]
fin_fields += [(m,"double",False,m) for m in METRICS+["opening_"+m for m in STOCK]+["prior_"+m for m in ("revenue","operating_income","net_income")]]
table("Finanse","analiza_finansowa.csv",fin_fields,measures)
table("Spółki","spolki_analityczne.csv",[(a,"string",True,b) for a,b in [("isin","ISIN"),("symbol","Symbol"),("name","Nazwa"),("sector","Branża"),("group","Grupa działalności")]])
table("Pochodzenie","pochodzenie_danych.csv",[(a,"string",True,a) for a in ("period_id","metric","method","filings")])
quotes=[
 ("Kurs zamknięcia","IF(HASONEVALUE('Spółki'[ISIN]), MAXX(TOPN(1,FILTER('Notowania',NOT ISBLANK('Notowania'[close])),'Notowania'[date],DESC),'Notowania'[close]))","Ostatni dostępny kurs w kontekście daty.","Notowania","0.00"),
 ("Zmiana kursu","IF(HASONEVALUE('Spółki'[ISIN]), VAR _rows=FILTER('Notowania',NOT ISBLANK('Notowania'[close])) VAR _start=MAXX(TOPN(1,_rows,'Notowania'[date],ASC),'Notowania'[close]) VAR _end=MAXX(TOPN(1,_rows,'Notowania'[date],DESC),'Notowania'[close]) RETURN IF(_start>0,DIVIDE(_end-_start,_start)))","Zmiana kursu według dostępnej serii GPW, bez potwierdzenia reinwestycji dywidend.","Notowania","0.0%")]
table("Notowania","notowania.csv",[(m,"string",True,m) for m in ("isin","source","currency","quality")]+[("date","dateTime",True,"date")]+[(m,"double",False,m) for m in ("open","high","low","close","volume")],quotes)
event_measures=[]
for n in (1,5,20):
    field=f"close_{n}"
    expr=f"MEDIANX(FILTER('Publikacje', NOT ISBLANK('Publikacje'[{field}]) && 'Publikacje'[reference_close] > 0), DIVIDE('Publikacje'[{field}]-'Publikacje'[reference_close],'Publikacje'[reference_close]))"
    event_measures.append((f"Zmiana kursu po {n} sesjach",expr,"Mediana zmiany kursu od ostatniej sesji przed publikacją do n-tej sesji po dacie publikacji.","Reakcja na wyniki","0.0%"))
for name,colname in (("P/E na publikacji rocznej","annual_eps"),("P/BV na publikacji rocznej","book_value_per_share")):
    event_measures.append((name,f"MEDIANX(FILTER('Publikacje', 'Publikacje'[{colname}] > 0 && 'Publikacje'[valuation_close] > 0), DIVIDE('Publikacje'[valuation_close], 'Publikacje'[{colname}]))","Pierwsza sesja po publikacji rocznej z potwierdzoną walutą PLN i raportowaną wartością na akcję.","Wycena","0.00"))
table("Publikacje","reakcje_na_raporty.csv",[(a,"string",True,a) for a in ("isin","filing_id","annual_eps_filing","book_value_per_share_filing")]+[(a,"dateTime",True,a) for a in ("publication_date","reference_date","date_1","date_5","date_20","valuation_date")]+[(a,"int64",True,a) for a in ("fiscal_year","fiscal_quarter")]+[(a,"double",False,a) for a in ("reference_close","close_1","close_5","close_20","valuation_close","annual_eps","book_value_per_share")],event_measures)
# Dates calculated in Power Query, independent from installed date hierarchies.
write(TABLES/"Daty.tmdl",'''table Daty
	column Data
		dataType: dateTime
		sourceColumn: Data
		summarizeBy: none
	partition Daty = m
		mode: import
		source =
			let
			    Start = #date(1990, 1, 1),
			    End = Date.EndOfYear(Date.From(DateTime.LocalNow())),
			    Dates = List.Dates(Start, Duration.Days(End-Start)+1, #duration(1,0,0,0)),
			    Result = Table.FromList(Dates, Splitter.SplitByNothing(), {"Data"}),
			    Typed = Table.TransformColumnTypes(Result, {{"Data", type date}})
			in Typed
''')
write(DEFINITION/"database.tmdl","database AnalizaGPW\n\tcompatibilityLevel: 1604\n")
write(DEFINITION/"model.tmdl","model Model\n\tculture: pl-PL\n\tsourceQueryCulture: en-US\n\tdefaultPowerBIDataSourceVersion: powerBI_V3\n\tdiscourageImplicitMeasures\n\n"+ "\n".join("ref table "+quoted(n) for n in ("Finanse","Spółki","Pochodzenie","Notowania","Publikacje","Daty"))+"\n")
folder=(ROOT/"data/export").as_posix()
write(DEFINITION/"expressions.tmdl",f'expression \'Folder danych\' = "{folder}" meta [IsParameterQuery=true, Type="Text", IsParameterQueryRequired=true]\n')
relationships=[("Finanse","isin","Spółki","ISIN"),("Notowania","isin","Spółki","ISIN"),("Finanse","period_end","Daty","Data"),("Notowania","date","Daty","Data"),("Pochodzenie","period_id","Finanse","period_id"),("Publikacje","isin","Spółki","ISIN"),("Publikacje","publication_date","Daty","Data")]
write(DEFINITION/"relationships.tmdl","\n".join(f"relationship Rel{i}\n\tfromColumn: {quoted(a)}.{quoted(b)}\n\ttoColumn: {quoted(c)}.{quoted(d)}\n" for i,(a,b,c,d) in enumerate(relationships,1)))
js(MODEL/"definition.pbism",{"$schema":"https://developer.microsoft.com/json-schemas/fabric/item/semanticModel/definitionProperties/1.0.0/schema.json","version":"4.2","settings":{"qnaEnabled":False}})
REPORT=PROJECT/(NAME+".Report")
for target,kind in ((MODEL,"SemanticModel"),(REPORT,"Report")):
    js(target/".platform",{"$schema":"https://developer.microsoft.com/json-schemas/fabric/gitIntegration/platformProperties/2.0.0/schema.json",
       "metadata":{"type":kind,"displayName":NAME},"config":{"version":"2.0","logicalId":str(uuid5(NAMESPACE_URL,"gpw-analiza-finansowa-"+kind))}})
js(REPORT/"definition.pbir",{"$schema":"https://developer.microsoft.com/json-schemas/fabric/item/report/definitionProperties/2.0.0/schema.json","version":"4.0","datasetReference":{"byPath":{"path":"../"+NAME+".SemanticModel"}}})
# Basic report shell, so the editable model can be opened in Power BI Desktop.
report_schema="https://developer.microsoft.com/json-schemas/fabric/item/report/definition/"
js(REPORT/"definition/version.json",{"$schema":report_schema+"versionMetadata/1.0.0/schema.json","version":"2.0.0"})
js(REPORT/"definition/report.json",{"$schema":report_schema+"report/3.2.0/schema.json",
    "themeCollection":{"baseTheme":{"name":"CY26SU02","reportVersionAtImport":{"visual":"2.6.0","report":"3.1.0","page":"2.3.0"},"type":"SharedResources"}},
    "resourcePackages":[{"name":"SharedResources","type":"SharedResources","items":[{"name":"CY26SU02","path":"BaseThemes/CY26SU02.json","type":"BaseTheme"}]}],
    "settings":{"useStylableVisualContainerHeader":True,"exportDataMode":"AllowSummarized","defaultDrillFilterOtherVisuals":True,"allowChangeFilterTypes":True,"useEnhancedTooltips":True,"useDefaultAggregateDisplayName":True}})
page="9bdbb7ec93694e9e8251"
js(REPORT/"definition/pages/pages.json",{"$schema":report_schema+"pagesMetadata/1.1.0/schema.json","pageOrder":[page],"activePageName":page})
js(REPORT/"definition/pages"/page/"page.json",{"$schema":report_schema+"page/2.1.0/schema.json","name":page,"displayName":"Analiza finansowa","displayOption":"FitToPage","height":720,"width":1280})
legacy=REPORT/"report.json"
if legacy.exists():legacy.unlink()
js(PROJECT/(NAME+".pbip"),{"$schema":"https://developer.microsoft.com/json-schemas/fabric/pbip/pbipProperties/1.0.0/schema.json","version":"1.0","artifacts":[{"report":{"path":NAME+".Report"}}],"settings":{"enableAutoRecovery":True}})
write(PROJECT/"Slownik miar.csv","Nazwa;Grupa;Opis\n"+"\n".join(f'"{n}";"{f}";"{d}"' for n,_,d,f,_ in measures+quotes+event_measures))
print(f"Model: {len(measures)+len(quotes)+len(event_measures)} miar, {len(relationships)} relacji")
