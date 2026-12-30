import hashlib, json, re
from pathlib import Path

ROOT = Path(__file__).parent.parent
MODEL = ROOT / "Power BI/Analiza finansowa GPW.SemanticModel/definition"
REPORT = ROOT / "Power BI/Analiza finansowa GPW.Report/definition"
TABLES = MODEL / "tables"
schema = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/"
def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
def ident(s): return hashlib.sha1(s.encode()).hexdigest()[:20]
def txt(path, value): path.write_text(value, encoding="utf-8")
def measure(name, formula, fmt=None):
    return f"\n\tmeasure '{name}' = {formula}\n" + (f"\t\tformatString: {fmt}\n" if fmt else "") + "\t\tdisplayFolder: Raport interaktywny\n"
def table(name, cols, source):
    content = f"table '{name}'\n"
    for col, dtype in cols:
        content += f"\n\tcolumn '{col}'\n\t\tdataType: {dtype}\n\t\tsourceColumn: {col}\n\t\tsummarizeBy: none\n"
        if col=="URL źródła": content += "\t\tdataCategory: WebUrl\n"
        if dtype=="dateTime": content += "\t\tformatString: yyyy-MM-dd\n"
    content += f"\n\tpartition '{name}' = m\n\t\tmode: import\n\t\tsource =\n" + "\n".join("\t\t\t"+l for l in source.splitlines())+"\n"
    txt(TABLES / f"{name}.tmdl", content)
    model = MODEL / "model.tmdl"
    s = model.read_text(encoding="utf-8-sig")
    if f"ref table '{name}'" not in s: txt(model, s.rstrip()+f"\nref table '{name}'\n")
def csv_source(file):
    return f'Csv.Document(File.Contents(#"Folder danych" & "/{file}"), [Delimiter=";", Encoding=65001, QuoteStyle=QuoteStyle.Csv])'
def constant(name, col, items):
    table(name, [(col,"string")], '#table(type table ['+col+' = text], {'+", ".join('{"'+x+'"}' for x in items)+'})')
table("Okres raportowy", [("Data","dateTime"),("Perspektywa","string")], f'''let
    Source = Table.PromoteHeaders({csv_source("analiza_finansowa.csv")}),
    Selected = Table.Distinct(Table.SelectColumns(Source, {{"period_end", "perspective"}})),
    Typed = Table.TransformColumnTypes(Selected, {{{{"period_end", type date}}, {{"perspective", type text}}}}, "en-US"),
    Renamed = Table.RenameColumns(Typed, {{{{"period_end","Data"}},{{"perspective","Perspektywa"}}}})
in Renamed''')
table("Waluta raportowa",[("Waluta","string")], "let Source=Table.PromoteHeaders("+csv_source("analiza_finansowa.csv")+"), Selected=Table.Distinct(Table.SelectColumns(Source, {"+chr(34)+"currency"+chr(34)+"})), Renamed=Table.RenameColumns(Selected, {{"+chr(34)+"currency"+chr(34)+","+chr(34)+"Waluta"+chr(34)+"}}) in Renamed")
positions=["Przychody","EBIT","Zysk netto","Aktywa","Aktywa obrotowe","Aktywa trwałe","Kapitał własny","Zobowiązania","Zobowiązania krótkoterminowe","Zobowiązania długoterminowe","Środki pieniężne","CFO","CFI","CFF","Nakłady inwestycyjne (CAPEX)","FCF"]
constant("Pozycje sprawozdania","Pozycja",positions)
table("Struktura bilansu",[("Strona","string"),("Pozycja","string")], '#table(type table [Strona=text, Pozycja=text], {{"Aktywa","Aktywa obrotowe"},{"Aktywa","Aktywa trwałe"},{"Finansowanie","Kapitał własny"},{"Finansowanie","Zobowiązania"}})')
constant("Składniki mostu EBIT","Pozycja",["1. EBIT poprzedni","2. Wpływ przychodów","3. Wpływ marży"])
constant("Horyzont sesji","Horyzont",["01 sesja","05 sesji","20 sesji"])
table("Pokrycie miar",[("Miara","string"),("Grupa","string"),("Perspektywa","string"),("Liczba spółek","int64")], f'''let
    Source = Table.PromoteHeaders({csv_source("pokrycie_71_miar.csv")}),
    Unpivot = Table.UnpivotOtherColumns(Table.RemoveColumns(Source,{{"Status"}}),{{"Miara","Grupa"}},"Perspektywa","Liczba spółek"),
    Typed = Table.TransformColumns(Unpivot, {{{{"Liczba spółek", each try Int64.From(_) otherwise null, Int64.Type}}}})
in Typed''')
table("Kontrola danych",[("ISIN","string"),("Data","dateTime"),("Status","string"),("Metoda","string"),("URL źródła","string")], f'''let
    Source = Table.PromoteHeaders({csv_source("bilans_kontrola_analityczna.csv")}),
    Reports = Table.SelectColumns(Table.PromoteHeaders({csv_source("raporty.csv")}),{{"id","url"}}),
    Selected = Table.SelectColumns(Source,{{"isin","period_end","status","filings"}}),
    Key = Table.AddColumn(Selected,"Key", each Text.Split([filings],"|"){{0}}, type text),
    Joined = Table.NestedJoin(Key,{{"Key"}},Reports,{{"id"}},"Raport",JoinKind.LeftOuter),
    Expanded = Table.ExpandTableColumn(Joined,"Raport",{{"url"}},{{"URL źródła"}}),
    Renamed = Table.RenameColumns(Table.RemoveColumns(Expanded,{{"Key"}}),{{{{"isin","ISIN"}},{{"period_end","Data"}},{{"status","Status"}},{{"filings","Metoda"}}}}),
    Typed = Table.TransformColumnTypes(Renamed,{{{{"Data",type date}}}},"en-US")
in Typed''')
rel = MODEL / "relationships.tmdl"
s=rel.read_text(encoding="utf-8-sig")
if "RelKontrola" not in s:
    txt(rel,s.rstrip()+ "\n\nrelationship RelKontrola\n\tfromColumn: 'Kontrola danych'.'ISIN'\n\ttoColumn: 'Spółki'.'ISIN'\n\nrelationship RelKontrolaData\n\tfromColumn: 'Kontrola danych'.'Data'\n\ttoColumn: 'Daty'.'Data'\n")
finance=TABLES/"Finanse.tmdl"
s=finance.read_text(encoding="utf-8-sig")
s=s.split("\n\t/// Warstwa wizualizacji raportu")[0]
base=dict(re.findall(r"\tmeasure '([^']+)' = [^\n]+\n\t\tformatString: ([^\n]+)",s))
m="\n\t/// Warstwa wizualizacji raportu"
m+=measure("Wybrana perspektywa",'SELECTEDVALUE(\'Okres raportowy\'[Perspektywa], "Rok")')
m+=measure("Wybrany okres",'''VAR p=[Wybrana perspektywa] VAR d=SELECTEDVALUE('Okres raportowy'[Data]) VAR endDate=MAXX(FILTER(ALL('Okres raportowy'), 'Okres raportowy'[Perspektywa]=p && IF(p="Rok",MONTH('Okres raportowy'[Data])=12 && DAY('Okres raportowy'[Data])=31, MONTH('Okres raportowy'[Data]) IN {3,6,9,12} && 'Okres raportowy'[Data]=EOMONTH('Okres raportowy'[Data],0))), 'Okres raportowy'[Data]) RETURN COALESCE(d,endDate)''',"yyyy-MM-dd")
m+=measure("Kontekst raportu",'''[Wybrana perspektywa] & " | " & FORMAT([Wybrany okres],"yyyy-MM-dd") & " | " & SELECTEDVALUE('Waluta raportowa'[Waluta],"PLN") & " | " & SELECTEDVALUE('Spółki'[Symbol],"Wszystkie spółki")''')
amount=set()
for name,fmt in base.items():
    is_amount=fmt=="#,0" and name not in ("Spółki z danymi","Pozycja w branży – marża EBIT","Przejście do straty","Zysk dodatni i CFO ujemne","Wzrost sprzedaży i spadek EBIT")
    if is_amount: amount.add(name)
    currency=", TREATAS({w},'Finanse'[currency])" if is_amount else ""
    expr=f'''VAR d=[Wybrany okres] VAR p=[Wybrana perspektywa] VAR w=SELECTEDVALUE('Waluta raportowa'[Waluta],"PLN") VAR axisDate=SELECTEDVALUE('Daty'[Data]) RETURN IF((ISINSCOPE('Daty'[Data]) || ISINSCOPE('Daty'[Okres fiskalny])),IF(axisDate<=d && axisDate>EDATE(d,-60) && IF(p="Rok",MONTH(axisDate)=MONTH(d) && DAY(axisDate)=DAY(d),MONTH(axisDate) IN {{3,6,9,12}} && axisDate=EOMONTH(axisDate,0)),CALCULATE([{name}],TREATAS({{p}},'Finanse'[perspective]){currency})),CALCULATE([{name}],TREATAS({{d}},'Daty'[Data]),TREATAS({{p}},'Finanse'[perspective]){currency}))'''
    if is_amount: expr=expr.replace("RETURN IF","RETURN DIVIDE(IF",1)+",1000000)"; fmt='#,0.0" mln"'
    m+=measure("Raport – "+name,expr,fmt)
switch=lambda col, items: "SWITCH(SELECTEDVALUE("+col+"),"+",".join(f'"{n}",[Raport – {n}]' for n in items)+")"
m+=measure("Wartość pozycji",switch("'Pozycje sprawozdania'[Pozycja]",positions),'#,0.0" mln"')
m+=measure("Udział w bazie",'''VAR rowName=SELECTEDVALUE('Pozycje sprawozdania'[Pozycja]) RETURN DIVIDE([Wartość pozycji],IF(rowName IN {"Aktywa","Aktywa obrotowe","Aktywa trwałe","Kapitał własny","Zobowiązania","Zobowiązania krótkoterminowe","Zobowiązania długoterminowe","Środki pieniężne"},[Raport – Aktywa],[Raport – Przychody]))''',"0.0%")
raw_switch="SWITCH(SELECTEDVALUE('Pozycje sprawozdania'[Pozycja]),"+",".join(f'"{n}",[{n}]' for n in positions)+")"
m+=measure("Wartość pozycji bazowa",raw_switch)
m+=measure("Zmiana pozycji r/r",'''VAR d=IF((ISINSCOPE('Daty'[Data]) || ISINSCOPE('Daty'[Okres fiskalny])),SELECTEDVALUE('Daty'[Data]),[Wybrany okres]) VAR p=[Wybrana perspektywa] VAR w=SELECTEDVALUE('Waluta raportowa'[Waluta],"PLN") VAR _previous=CALCULATE([Wartość pozycji bazowa],REMOVEFILTERS('Daty'),TREATAS({EDATE(d,-12)},'Daty'[Data]),TREATAS({p},'Finanse'[perspective]),TREATAS({w},'Finanse'[currency])) VAR _current=[Wartość pozycji]*1000000 RETURN IF(NOT ISBLANK(_current) && _previous>0,DIVIDE(_current-_previous,_previous))''',"0.0%")
m+=measure("Wartość struktury bilansu",'''IF(NOT ISBLANK([Raport – Aktywa obrotowe]) && NOT ISBLANK([Raport – Aktywa trwałe]) && NOT ISBLANK([Raport – Kapitał własny]) && NOT ISBLANK([Raport – Zobowiązania]),'''+switch("'Struktura bilansu'[Pozycja]",["Aktywa obrotowe","Aktywa trwałe","Kapitał własny","Zobowiązania"])+")",'#,0.0" mln"')
m+=measure("Wartość mostu EBIT",'''SWITCH(SELECTEDVALUE('Składniki mostu EBIT'[Pozycja]),"1. EBIT poprzedni",[EBIT poprzedni – porównywalna próba],"2. Wpływ przychodów",[Raport – Wpływ zmiany przychodów na EBIT],"3. Wpływ marży",[Raport – Wpływ zmiany marży na EBIT])''','#,0.0" mln"')
m+=measure("Liczba pozycji",'''VAR d=[Wybrany okres] VAR p=[Wybrana perspektywa] RETURN CALCULATE(COUNTROWS('Pochodzenie'),TREATAS({d},'Daty'[Data]),TREATAS({p},'Finanse'[perspective]))''',"#,0")
m+=measure("Pokrycie – liczba spółek","MAX('Pokrycie miar'[Liczba spółek])","#,0")
m+=measure("Reakcja według horyzontu",'''SWITCH(SELECTEDVALUE('Horyzont sesji'[Horyzont]),"01 sesja",[Zmiana kursu po 1 sesjach],"05 sesji",[Zmiana kursu po 5 sesjach],"20 sesji",[Zmiana kursu po 20 sesjach])''',"0.0%")
m+=measure("Kontrola w okresie",'''IF(SELECTEDVALUE('Kontrola danych'[Data])=[Wybrany okres],1)''',"0")
# Keep the original table partition and columns intact.
txt(finance,s.rstrip()+"\n"+m)
# Visual construction
NAVY="#142B49"; BG="#F4F6F9"; INK="#202C3A"; WHITE="#FFFFFF"
def lit(v):
    value = ("true" if v else "false") if isinstance(v,bool) else str(v)+"D" if isinstance(v,(int,float)) else "'"+v.replace("'","''")+"'"
    return {"expr":{"Literal":{"Value":value}}}
def fill(c): return {"solid":{"color":lit(c)}}
def props(**kwargs): return [{"properties":{k: (v if isinstance(v,dict) else lit(v)) for k,v in kwargs.items()}}]
def project(field):
    t,n,kind = field
    return {"field":{kind:{"Expression":{"SourceRef":{"Entity":t}},"Property":n}},"queryRef":t+"."+n,"nativeQueryRef":n,"displayName":n.removeprefix("Raport – ")}
def c(t,n): return (t,n,"Column")
def f(n): return ("Finanse","Raport – "+n,"Measure")
def h(n): return ("Finanse",n,"Measure")
def ms(t,n): return(t,n,"Measure")
def fs(*names): return [f(n) for n in names]
def panel(title):
    result={"background":props(show=True,color=fill(WHITE),transparency=0),"border":props(show=False),"padding":props(top=10,bottom=10,left=12,right=12)}
    if title: result["title"]=props(show=True,text=title,fontSize=17,fontColor=fill(NAVY),fontFamily="Segoe UI Semibold")
    return result
def visual(page,key,type_,box,roles=None,title=None,objects=None,container=None):
    name=ident(page+key)
    x,y,w,ht=box
    v={"visualType":type_,"visualContainerObjects":container if container is not None else panel(title)}
    if roles: v["query"]={"queryState":{r:{"projections":[project(i) for i in l]} for r,l in roles.items()}}
    if objects: v["objects"]=objects
    if roles: v["drillFilterOtherVisuals"]=True
    write(REPORT/"pages"/page/"visuals"/name/"visual.json",{"$schema":schema+"visualContainer/2.9.0/schema.json","name":name,"position":{"x":x,"y":y,"z":y*100+x,"width":w,"height":ht,"tabOrder":y*100+x},"visual":v})
    return name
def textbox(page,key,box,lines,dark=False):
    runs=[{"textRuns":[{"value":label,"textStyle":{"fontFamily":"Segoe UI Semibold" if size>=24 else "Segoe UI","fontSize":f"{size}px","color":WHITE if dark else color}}],"horizontalTextAlignment":"left"} for label,size,color in lines]
    return visual(page,key,"textbox",box,objects={"general":[{"properties":{"paragraphs":runs}}]},container={"background":props(show=dark,color=fill(NAVY),transparency=0),"border":props(show=False),"padding":props(top=3,bottom=3,left=6,right=6)})
def slicer(page,key,box,field,title,mode="Dropdown",single=False):
    return visual(page,key,"slicer",box,{"Values":[field]},objects={"data":props(mode=mode),"selection":props(singleSelect=single),"header":props(show=True,text=title,fontColor=fill(NAVY))})
def card(page,k,box,field):
    return visual(page,k,"cardVisual",box,{"Data":[field]},objects={"value":[{"properties":{"fontSize":lit(34),"fontColor":fill(NAVY)},"selector":{"id":"default"}}],"label":[{"properties":{"fontSize":lit(14)},"selector":{"id":"default"}}],"padding":[{"properties":{"paddingUniform":lit(8)},"selector":{"id":"default"}}]})
def chart(page,key,type_,box,title,roles):
    return visual(page,key,type_,box,roles,title)
def datatable(page,title,fields):
    return visual(page,"detail","tableEx",(32,678,1856,355),{"Values":fields},title)
pages = [
("Przegląd zarządczy","Kondycja finansowa i dynamika wyników sektora przedsiębiorstw.","Przegląd"),
("Profil finansowy emitenta","Kompleksowy obraz sprawozdań wybranego przedsiębiorstwa.","Profil emitenta"),
("Wyniki operacyjne i rentowność","Źródła zmian wyników i efektywność działalności.","Rentowność"),
("Przepływy pieniężne i inwestycje","Zdolność do generowania gotówki i finansowania inwestycji.","Przepływy"),
("Płynność i kapitał obrotowy","Płynność krótkoterminowa i efektywność cyklu operacyjnego.","Płynność"),
("Finansowanie i zwrot z kapitału","Struktura finansowania oraz czynniki zwrotu na kapitale.","Finansowanie"),
("Benchmark branżowy","Pozycja konkurencyjna spółek w obrębie branż.","Benchmark"),
("Perspektywa rynkowa","Ocena wyceny i reakcji rynku na publikacje wyników.","Rynek"),
("Metodologia i jakość danych","Pokrycie danych, pochodzenie wartości i kontrola spójności.","Jakość danych")]
ids=["9bdbb7ec93694e9e8251"]+[ident(t[0]) for t in pages[1:]]
kpis=[
fs("Spółki z danymi","Dynamika przychodów r/r","Marża operacyjna","ROE","Odsetek dodatniego CFO"),
fs("Przychody","EBIT","Zysk netto","CFO","Kapitał własny"),
fs("Dynamika przychodów r/r","Dynamika EBIT r/r","Marża operacyjna","Marża netto","Marża EBITDA"),
fs("CFO","FCF","Nakłady inwestycyjne (CAPEX)","Cash Conversion Ratio","Intensywność inwestycji"),
fs("Current Ratio","Quick Ratio","Cash Ratio","Kapitał obrotowy netto","CCC"),
fs("Ogólne zadłużenie","Udział kapitału własnego","ROA","ROE","Net Debt / EBITDA"),
fs("Marża operacyjna","Mediana branży – marża EBIT","Pozycja w branży – marża EBIT","ROE","Spółki z danymi"),
[ms("Notowania","Kurs zamknięcia"),ms("Notowania","Zmiana kursu"),ms("Publikacje","P/E na publikacji rocznej"),ms("Publikacje","P/BV na publikacji rocznej")],
fs("Spółki z danymi","Pokrycie przychodów","Pokrycie CFO","Pokrycie CAPEX")]
date=c("Daty","Data"); company=c("Spółki","Nazwa"); sector=c("Spółki","Branża"); isin=c("Spółki","ISIN")
def trend(p,key,title,names,box=(32,372,1128,286),type_="lineChart"):
    return chart(p,key,type_,box,title,{"Category":[date],"Y":fs(*names)})
def bars(p,key,title,field,names,box=(1184,372,704,286),type_="clusteredBarChart"):
    return chart(p,key,type_,box,title,{"Category":[field],"Y":fs(*names)})
for i,(title,subtitle,short) in enumerate(pages):
    p=ids[i]
    page={"$schema":schema+"page/2.1.0/schema.json","name":p,"displayName":title,"displayOption":"FitToPage","height":1080,"width":1920,"objects":{"background":props(color=fill(BG),transparency=0),"outspace":props(color=fill(BG),transparency=0)}}
    write(REPORT/"pages"/p/"page.json",page)
    textbox(p,"heading",(26,14,1000,72),[(title,30,NAVY),(subtitle,17,"#697586")])
    nav=visual(p,"navigation","pageNavigator",(32,95,1856,56),container={"background":props(show=True,color=fill(NAVY),transparency=0),"padding":props(top=4,bottom=4,left=4,right=4)})
    slicer(p,"company",(32,164,420,78),company,"Emitent",single=i in (1,7))
    slicer(p,"sector",(466,164,395,78),sector,"Branża")
    if i==7:
        slicer(p,"sessions",(875,164,1013,78),date,"Zakres sesji i publikacji","Between")
    else:
        slicer(p,"perspective",(875,164,310,78),c("Okres raportowy","Perspektywa"),"Perspektywa",single=True)
        slicer(p,"period",(1199,164,380,78),c("Okres raportowy","Data"),"Okres sprawozdawczy",single=True)
        slicer(p,"currency",(1593,164,295,78),c("Waluta raportowa","Waluta"),"Waluta kwot",single=True)
        card(p,"context",(1120,13,768,72),h("Kontekst raportu"))
    n=len(kpis[i]); width=(1856-24*(n-1))//n
    for j,k in enumerate(kpis[i]): card(p,f"kpi{j}",(32+j*(width+24),250,width,110),k)
    L=(32,372,1128,286); R=(1184,372,704,286)
    if i==0:
        trend(p,"trend","Trend rentowności i wzrostu",["Dynamika przychodów r/r","Marża operacyjna","Marża netto"])
        bars(p,"sectorprofit","Odsetek rentownych spółek według branży",sector,["Odsetek rentownych spółek"])
        datatable(p,"Monitor istotnych zmian wyniku",[company,isin,sector]+fs("Dynamika przychodów r/r","Dynamika EBIT r/r","Marża operacyjna","Przejście do straty","Zysk dodatni i CFO ujemne"))
    elif i==1:
        trend(p,"trend","Przychody i EBIT w ujęciu historycznym",["Przychody","EBIT"],type_="clusteredColumnChart")
        chart(p,"balance","hundredPercentStackedBarChart",R,"Struktura bilansu – aktywa i finansowanie",{"Category":[c("Struktura bilansu","Strona")],"Series":[c("Struktura bilansu","Pozycja")],"Y":[h("Wartość struktury bilansu")]})
        visual(p,"detail","pivotTable",(32,678,1856,355),{"Rows":[c("Pozycje sprawozdania","Pozycja")],"Columns":[c("Daty","Okres fiskalny")],"Values":[h("Wartość pozycji"),h("Zmiana pozycji r/r"),h("Udział w bazie")]},"Sprawozdania finansowe – analiza pozioma i pionowa")
    elif i==2:
        chart(p,"bridge","waterfallChart",L,"Most zmiany wyniku operacyjnego",{"Category":[c("Składniki mostu EBIT","Pozycja")],"Y":[h("Wartość mostu EBIT")]})
        trend(p,"trend","Ewolucja marż",["Marża operacyjna","Marża netto","Marża EBITDA"],R)
        datatable(p,"Wyniki i dynamika na tle okresu porównawczego",[company,isin]+fs("Przychody","EBIT","Zysk netto","Dynamika przychodów r/r","Dynamika EBIT r/r","Dynamika zysku netto r/r","Marża operacyjna"))
    elif i==3:
        trend(p,"cash","Przepływy operacyjne, inwestycyjne i finansowe",["CFO","CFI","CFF"],type_="clusteredColumnChart")
        trend(p,"quality","Jakość zysku i konwersja gotówki",["Marża netto","Marża przepływów operacyjnych"],R)
        datatable(p,"Przepływy i inwestycje według spółek",[company,isin]+fs("Zysk netto","CFO","CFI","CFF","Nakłady inwestycyjne (CAPEX)","FCF","Cash Conversion Ratio","Zysk dodatni i CFO ujemne"))
    elif i==4:
        trend(p,"liquid","Dynamika wskaźników płynności",["Current Ratio","Quick Ratio","Cash Ratio"])
        trend(p,"cycle","Cykl należności, zapasów i zobowiązań",["DSO","DIO","DPO"],R)
        datatable(p,"Kapitał obrotowy – porównanie spółek",[company,isin]+fs("Aktywa obrotowe","Zobowiązania krótkoterminowe","Kapitał obrotowy netto","Current Ratio","Quick Ratio","DSO","DIO","DPO","CCC"))
    elif i==5:
        bars(p,"capital","Struktura kapitału i zobowiązań",company,["Kapitał własny","Zobowiązania"],L,"barChart")
        trend(p,"return","Zwrot z kapitału i aktywów",["ROE","ROA"],R)
        datatable(p,"DuPont i stabilność finansowania",[company,isin]+fs("Marża netto","Rotacja aktywów","Mnożnik kapitałowy","ROE DuPonta","Debt to Equity","Dług netto","Net Debt / EBITDA","Pokrycie odsetek"))
    elif i==6:
        chart(p,"scatter","scatterChart",L,"Wzrost przychodów a rentowność operacyjna",{"Category":[company],"X":[f("Dynamika przychodów r/r")],"Y":[f("Marża operacyjna")],"Size":[f("Przychody")]})
        bars(p,"rank","Ranking spółek według marży EBIT",company,["Marża operacyjna"])
        datatable(p,"Macierz porównawcza wybranej branży",[company,isin,sector]+fs("Przychody","Marża operacyjna","Mediana branży – marża EBIT","Pozycja w branży – marża EBIT","ROE","Current Ratio","Ogólne zadłużenie","Cash Conversion Ratio"))
    elif i==7:
        chart(p,"price","lineChart",L,"Historyczny kurs akcji",{"Category":[date],"Y":[ms("Notowania","Kurs zamknięcia")]})
        chart(p,"reaction","clusteredColumnChart",R,"Reakcja po publikacji: 1, 5 i 20 sesji",{"Category":[c("Horyzont sesji","Horyzont")],"Y":[h("Reakcja według horyzontu")]})
        datatable(p,"Rejestr publikacji i wycen",[c("Publikacje",n) for n in ["publication_date","fiscal_year","fiscal_quarter"]]+[ms("Publikacje",n) for n in ["Zmiana kursu po 1 sesjach","Zmiana kursu po 5 sesjach","Zmiana kursu po 20 sesjach","P/E na publikacji rocznej","P/BV na publikacji rocznej"]])
    else:
        visual(p,"coverage","pivotTable",L,{"Rows":[c("Pokrycie miar","Miara")],"Columns":[c("Pokrycie miar","Perspektywa")],"Values":[h("Pokrycie – liczba spółek")]},"Macierz pokrycia wskaźników")
        chart(p,"origin","clusteredBarChart",R,"Metody pozyskania i rekonstrukcji",{"Category":[c("Pochodzenie","method")],"Y":[h("Liczba pozycji")]})
        datatable(p,"Rejestr kontroli i odnośniki do raportów",[c("Kontrola danych",n) for n in ["ISIN","Data","Status","Metoda","URL źródła"]]+[h("Kontrola w okresie")])
    textbox(p,"footer",(32,1040,1856,30),[("GPW  •  Źródła: raporty okresowe emitentów i notowania  |  Braki danych wyświetlane jako puste wartości  |  Kwoty w mln wybranej waluty",14,"#697586")])
write(REPORT/"pages/pages.json",{"$schema":schema+"pagesMetadata/1.1.0/schema.json","pageOrder":ids,"activePageName":ids[0]})
print(f"9 pages, {sum(1 for _ in (REPORT/'pages').glob('*/visuals/*/visual.json'))} visuals; {len(base)} financial report measures")

# The same fiscal selections follow the analyst between financial pages.
# Market session dates remain independent; emitent selection on the detail page
# is deliberately local, allowing the ISIN drillthrough filter to work.
for i,p in enumerate(ids):
    for key in ("sector","perspective","period","currency","company"):
        path=REPORT/"pages"/p/"visuals"/ident(p+key)/"visual.json"
        if not path.exists(): continue
        data=json.loads(path.read_text(encoding="utf-8"))
        if key!="company" or i not in (1,7):
            data["visual"]["syncGroup"]={"groupName":"GPW-"+key,"fieldChanges":True,"filterChanges":True}
        if i==7 and key=="company":
            field={"Column":{"Expression":{"SourceRef":{"Source":"s"}},"Property":"Nazwa"}}
            value={"Literal":{"Value":"'KGHM POLSKA MIEDŹ SPÓŁKA AKCYJNA'"}}
            data["visual"]["objects"]["general"]=[{"properties":{"filter":{"filter":{"Version":2,"From":[{"Name":"s","Entity":"Spółki","Type":0}],"Where":[{"Condition":{"In":{"Expressions":[field],"Values":[[value]]}}}]}}}}]
        write(path,data)
    navpath=REPORT/"pages"/p/"visuals"/ident(p+"navigation")/"visual.json"
    d=json.loads(navpath.read_text(encoding="utf-8"))
    d["visual"]["visualContainerObjects"]["background"]=props(show=True,color=fill(WHITE),transparency=0)
    write(navpath,d)
    contextpath=REPORT/"pages"/p/"visuals"/ident(p+"context")/"visual.json"
    if contextpath.exists():
        d=json.loads(contextpath.read_text(encoding="utf-8"))
        d["visual"]["objects"]["value"][0]["properties"]["fontSize"]=lit(17)
        write(contextpath,d)
    # Provide an accessible clear-all action on every page, separate from the navigator.
    visual(p,"clear","actionButton",(1712,15,176,48),objects={
        "text":props(show=True,text="Wyczyść filtry",fontSize=13,fontColor=fill(NAVY)),
        },container={"background":props(show=True,color=fill(WHITE),transparency=0),
        "visualLink":props(show=True,type="ClearAllSlicers")})
    # Context card and reset action have independent positions.
    if contextpath.exists():
        d=json.loads(contextpath.read_text(encoding="utf-8"))
        d["position"]["width"]=560
        write(contextpath,d)
# Drillthrough uses the stable identifier projected by the comparison tables.
p=ids[1]; path=REPORT/"pages"/p/"page.json"; d=json.loads(path.read_text(encoding="utf-8"))
field=project(isin)["field"]; filter_id="Filter"+ident("GPW-ISIN")+"abcd"
d["filterConfig"]={"filters":[{"name":filter_id,"field":field,"type":"Categorical","howCreated":"Drillthrough"}]}
d["pageBinding"]={"name":"Pod","type":"Drillthrough","parameters":[{"name":"Param_"+filter_id,"boundFilter":filter_id,"fieldExpr":field}]}
write(path,d)
# One palette for the analytical report, including charts where series colors follow the theme.
theme_name="GPW-9db09844-5d19-4fc7-a14a-6392df598bff.json"
theme={"visualStyles":{"cardVisual":{"*":{"layout":[{"$id":"default","backgroundShow":False}]}}},"name":theme_name,"dataColors":["#3566A5","#006C75","#536D9E","#18786D","#B27819","#A53547","#8596AA","#697586"],"background":"#F4F6F9","foreground":"#202C3A","tableAccent":"#006C75","good":"#18786D","bad":"#A53547","neutral":"#697586","textClasses":{"title":{"fontFace":"Segoe UI Semibold","fontSize":17,"color":"#142B49"},"header":{"fontFace":"Segoe UI Semibold","fontSize":13,"color":"#142B49"},"label":{"fontFace":"Segoe UI","fontSize":12,"color":"#202C3A"},"callout":{"fontFace":"Segoe UI Semibold","fontSize":34,"color":"#142B49"}}}
write(REPORT.parent/"StaticResources"/"RegisteredResources"/theme_name,theme)
report_path=REPORT/"report.json"
d=json.loads(report_path.read_text(encoding="utf-8-sig"))
d["themeCollection"]["customTheme"]={"name":theme_name,"reportVersionAtImport":d["themeCollection"]["baseTheme"]["reportVersionAtImport"],"type":"RegisteredResources"}
d["resourcePackages"]=[x for x in d["resourcePackages"] if x["name"]!="RegisteredResources"]+[{"name":"RegisteredResources","type":"RegisteredResources","items":[{"name":theme_name,"path":theme_name,"type":"CustomTheme"}]}]
write(report_path,d)



# Profile defaults to a single identifiable issuer. A drillthrough or explicit
# company selection takes precedence; a multi-company filter suppresses the profile.
extra=""
profile_fields=["Raport – "+n for n in ["Przychody","EBIT","Zysk netto","CFO","Kapitał własny"]]+["Wartość struktury bilansu","Wartość pozycji","Zmiana pozycji r/r","Udział w bazie"]
for n in profile_fields:
    fmt="0.0%" if n in ["Zmiana pozycji r/r","Udział w bazie"] else '#,0.0" mln"'
    extra+=measure("Profil – "+n.removeprefix("Raport – "),f'IF(HASONEVALUE(\'Spółki\'[ISIN]),[{n}],IF(NOT ISFILTERED(\'Spółki\'),CALCULATE([{n}],TREATAS({{"KGHM"}},\'Spółki\'[Symbol]))))',fmt)
extra+=measure("Kontekst profilu",'''[Wybrana perspektywa] & " | " & FORMAT([Wybrany okres],"yyyy-MM-dd") & " | " & SELECTEDVALUE('Waluta raportowa'[Waluta],"PLN") & " | " & IF(HASONEVALUE('Spółki'[ISIN]),SELECTEDVALUE('Spółki'[Symbol]),IF(NOT ISFILTERED('Spółki'),"KGHM","Wybierz emitenta"))''')
txt(finance,finance.read_text(encoding="utf-8").rstrip()+"\n"+extra)
p=ids[1]
for path in (REPORT/"pages"/p/"visuals").glob("*/visual.json"):
    d=json.loads(path.read_text(encoding="utf-8"))
    for role in d["visual"].get("query",{}).get("queryState",{}).values():
        for projection in role["projections"]:
            field=projection["field"].get("Measure",{})
            n=field.get("Property")
            if n in profile_fields or n=="Kontekst raportu":
                new="Kontekst profilu" if n=="Kontekst raportu" else "Profil – "+n.removeprefix("Raport – ")
                display=projection.get("displayName")
                projection.update(project(h(new)))
                projection["displayName"]=display
    write(path,d)
# Improve legibility at fit-to-page. Labels above the callout prevent clipping.
# The displayed values are already in millions, so disable automatic K/M scaling.
for p in ids:
    for path in (REPORT/"pages"/p/"visuals").glob("*/visual.json"):
        d=json.loads(path.read_text(encoding="utf-8"))
        v=d["visual"]; t=v["visualType"]
        if t=="cardVisual":
            is_context=path.parent.name==ident(p+"context")
            v["objects"]["value"][0]["properties"].update(fontSize=lit(17 if is_context else 27),labelDisplayUnits=lit(1),showBlankAs=lit("—"))
            v["objects"]["label"][0]["properties"].update(show=lit(not is_context),position=lit("aboveValue"),fontSize=lit(13),fontColor=fill(NAVY),textWrap=lit(True))
            v["objects"]["padding"][0]["properties"]["paddingUniform"]=lit(0)
            v["objects"]["outline"]=[{"properties":{"show":lit(False)},"selector":{"id":"default"}}]
            v["visualContainerObjects"]["padding"]=props(top=3,bottom=3,left=12,right=12)
        elif t=="actionButton":
            v["objects"]["text"]=[{"properties":{"show":lit(True)}},{"properties":{"text":lit("Wyczyść filtry"),"fontSize":lit(12),"fontColor":fill(NAVY),"horizontalAlignment":lit("center")},"selector":{"id":"default"}}]
            v["objects"]["fill"]=[{"properties":{"show":lit(True)}},{"properties":{"fillColor":fill(WHITE)},"selector":{"id":"default"}}]
            v["objects"]["outline"]=props(show=False)
            d["howCreated"]="InsertVisualButton"
        elif t in ("tableEx","pivotTable"):
            # Totals across unrelated positions or snapshots have no economic meaning.
            if t=="pivotTable":
                v.setdefault("objects",{})["subTotals"]=props(rowSubtotals=False,columnSubtotals=False)
        if p==ids[7] and t=="tableEx":
            labels={"publication_date":"Data publikacji","fiscal_year":"Rok obrotowy","fiscal_quarter":"Kwartał","Zmiana kursu po 1 sesjach":"1 sesja","Zmiana kursu po 5 sesjach":"5 sesji","Zmiana kursu po 20 sesjach":"20 sesji"}
            for projection in v["query"]["queryState"]["Values"]["projections"]:
                name=projection["nativeQueryRef"]
                projection["displayName"]=labels.get(name,name)
        write(path,d)
# Back action for the drillthrough profile is placed beside the reset action.
p=ids[1]
visual(p,"back","actionButton",(990,15,114,48),objects={
    "text":[{"properties":{"show":lit(True)}},{"properties":{"text":lit("Powrót"),"fontSize":lit(12),"fontColor":fill(NAVY)},"selector":{"id":"default"}}],
    "outline":props(show=False)},container={"background":props(show=True,color=fill(WHITE),transparency=0),"visualLink":props(show=True,type="Back")})

# The statement matrix uses actual fiscal dates rather than every calendar day.
# Joining to the export preserves non-standard closing dates without a 13k-column scan.
datefile=TABLES/"Daty.tmdl"
date_text=datefile.read_text(encoding="utf-8-sig")
if "column 'Okres fiskalny'" not in date_text:
    date_text=date_text.replace("\tpartition Daty = m", "\tcolumn 'Okres fiskalny'\n\t\tdataType: dateTime\n\t\tsourceColumn: Okres fiskalny\n\t\tsummarizeBy: none\n\t\tformatString: yyyy-MM-dd\n\n\tpartition Daty = m")
    date_text=date_text.replace("type date}})\n\t\t\tin Typed",f'''type date}}}}),
    \t\t\t    FiscalSource = Table.PromoteHeaders({csv_source("analiza_finansowa.csv")}),
    \t\t\t    FiscalDates = Table.TransformColumnTypes(Table.Distinct(Table.SelectColumns(FiscalSource,{{"period_end"}})),{{{{"period_end",type date}}}},"en-US"),
    \t\t\t    Joined = Table.NestedJoin(Typed,{{"Data"}},FiscalDates,{{"period_end"}},"Fiscal",JoinKind.LeftOuter),
    \t\t\t    Expanded = Table.ExpandTableColumn(Joined,"Fiscal",{{"period_end"}},{{"Okres fiskalny"}})
    \t\t\tin Expanded'''.replace("    \t","\t"))
    txt(datefile,date_text)
# Outliers remain available in the comparison table; limit only the scatter plot.
extra=measure("Benchmark – wzrost na wykresie",'''VAR x=[Raport – Dynamika przychodów r/r] VAR y=[Raport – Marża operacyjna] RETURN IF(NOT ISBLANK(x) && NOT ISBLANK(y) && x>=-1 && x<=2 && y>=-1 && y<=1,x)''',"0.0%")
extra+=measure("Benchmark – marża na wykresie",'''VAR x=[Benchmark – wzrost na wykresie] RETURN IF(NOT ISBLANK(x),[Raport – Marża operacyjna])''',"0.0%")
txt(finance,finance.read_text(encoding="utf-8").rstrip()+"\n"+extra)
path=REPORT/"pages"/ids[6]/"visuals"/ident(ids[6]+"scatter")/"visual.json"
d=json.loads(path.read_text(encoding="utf-8"))
v=d["visual"]
v["query"]["queryState"]["X"]["projections"]=[project(h("Benchmark – wzrost na wykresie"))]
v["query"]["queryState"]["Y"]["projections"]=[project(h("Benchmark – marża na wykresie"))]
v["visualContainerObjects"]["title"]=props(show=True,text="Wzrost a rentowność | zakres: −100% do +200% / −100% do +100%",fontSize=15,fontColor=fill(NAVY))
write(path,d)
# Explicit sorting on key comparative views.
for index,key,metric in [(0,"sectorprofit","Odsetek rentownych spółek"),(5,"capital","Kapitał własny"),(6,"rank","Marża operacyjna")]:
    path=REPORT/"pages"/ids[index]/"visuals"/ident(ids[index]+key)/"visual.json"
    d=json.loads(path.read_text(encoding="utf-8"))
    d["visual"]["query"]["sortDefinition"]={"sort":[{"field":project(f(metric))["field"],"direction":"Descending"}]}
    write(path,d)
print("Wizualizacje po dopracowaniu:",sum(1 for _ in (REPORT/"pages").glob("*/visuals/*/visual.json")))

# The opening and closing values in the EBIT waterfall use exactly the same
# eligible records as the two pre-existing bridge decomposition measures.
eligible="NOT ISBLANK('Finanse'[revenue]) && NOT ISBLANK('Finanse'[operating_income]) && NOT ISBLANK('Finanse'[prior_revenue]) && NOT ISBLANK('Finanse'[prior_operating_income]) && 'Finanse'[prior_revenue]>0 && 'Finanse'[revenue]>0"
extra=measure("EBIT poprzedni – porównywalna próba",f'''VAR d=[Wybrany okres] VAR p=[Wybrana perspektywa] VAR w=SELECTEDVALUE('Waluta raportowa'[Waluta],"PLN") RETURN DIVIDE(CALCULATE(SUMX(FILTER('Finanse',{eligible}),'Finanse'[prior_operating_income]),TREATAS({{d}},'Daty'[Data]),TREATAS({{p}},'Finanse'[perspective]),TREATAS({{w}},'Finanse'[currency])),1000000)''','#,0.0" mln"')
extra+=measure("EBIT bieżący – porównywalna próba",'''VAR opening=[EBIT poprzedni – porównywalna próba] RETURN IF(NOT ISBLANK(opening),opening+[Raport – Zmiana EBIT – porównywalna próba])''','#,0.0" mln"')
txt(finance,finance.read_text(encoding="utf-8").rstrip()+"\n"+extra)
path=REPORT/"pages"/ids[2]/"visuals"/ident(ids[2]+"bridge")/"visual.json"
d=json.loads(path.read_text(encoding="utf-8"))
d["visual"]["visualContainerObjects"]["title"]=props(show=True,text="Most EBIT – okres poprzedni, wpływy i wynik bieżący",fontSize=17,fontColor=fill(NAVY))
write(path,d)
# Compact footnotes supply per-KPI effective sample size and a comparable
# year-on-year change where it has a meaningful interpretation.
extra=""
for i,fields in enumerate(kpis):
    if i==7: continue
    for j,field in enumerate(fields):
        n=field[1].removeprefix("Raport – ")
        wrapper=("Profil – " if i==1 else "Raport – ")+n
        is_amount=n in amount
        is_percent=base.get(n,"")=="0.0%"
        if i==1:
            sample=f'IF(ISBLANK([{wrapper}]),0,1)'
        else:
            sample=f'COALESCE(COUNTROWS(FILTER(VALUES(\'Spółki\'[ISIN]),NOT ISBLANK(CALCULATE([{wrapper}])))),0)'
        prior=f'''CALCULATE([{wrapper}],REMOVEFILTERS('Okres raportowy'[Data]),TREATAS({{EDATE(d,-12)}},'Okres raportowy'[Data]))'''
        if n.startswith("Dynamika") or n in ("Pozycja w branży – marża EBIT","Spółki z danymi"):
            expression=f'"Próba: " & FORMAT({sample},"#,0")'
        else:
            delta='IF(_prior>0,FORMAT(DIVIDE(_now-_prior,_prior),"+0.0%;-0.0%;0.0%"),"—")' if is_amount else ('FORMAT((_now-_prior)*100,"+0.0;-0.0;0.0") & " p.p."' if is_percent else 'FORMAT(_now-_prior,"+0.00;-0.00;0.00")')
            expression=f'''VAR d=[Wybrany okres] VAR _now=[{wrapper}] VAR _prior={prior} VAR _sample={sample} RETURN "Próba: " & FORMAT(_sample,"#,0") & "  |  r/r: " & IF(NOT ISBLANK(_now) && NOT ISBLANK(_prior),{delta},"—")'''
        name=f"KPI opis {i+1}.{j+1}"
        if i==6 and j in (1,2):
            hint="Wybierz jedną branżę" if j==1 else "Wybierz jednego emitenta"
            expression=f'IF(ISBLANK([{wrapper}]),"{hint}",({expression}))'
        extra+=measure(name,expression)
        p=ids[i]
        path=REPORT/"pages"/p/"visuals"/ident(p+f"kpi{j}")/"visual.json"
        d=json.loads(path.read_text(encoding="utf-8")); box=d["position"]; w=box["width"]; x=box["x"]
        visual(p,f"kpi-note{j}","cardVisual",(x,358,w,40),{"Data":[h(name)]},objects={
            "value":[{"properties":{"fontSize":lit(12),"fontColor":fill("#697586"),"textWrap":lit(False),"showBlankAs":lit("—")},"selector":{"id":"default"}}],
            "label":[{"properties":{"show":lit(False)},"selector":{"id":"default"}}],
            "outline":[{"properties":{"show":lit(False)},"selector":{"id":"default"}}],
            "padding":[{"properties":{"paddingUniform":lit(0)},"selector":{"id":"default"}}]},
            container={"background":props(show=True,color=fill(WHITE),transparency=0),"padding":props(top=0,bottom=0,left=8,right=8)})
    # Increase the card band and keep both primary charts equally aligned.
    for path in (REPORT/"pages"/ids[i]/"visuals").glob("*/visual.json"):
        d=json.loads(path.read_text(encoding="utf-8"))
        if d["position"]["y"]==372:
            d["position"]["y"]=408
            d["position"]["height"]=250
            write(path,d)
txt(finance,finance.read_text(encoding="utf-8").rstrip()+"\n"+extra)
# Consolidate source extraction method prefixes for readability, while the
# full method and source identifiers remain in Pochodzenie.
originfile=TABLES/"Pochodzenie.tmdl"; origin=originfile.read_text(encoding="utf-8-sig")
if "column 'Metoda analityczna'" not in origin:
    origin=origin.replace("\tpartition 'Pochodzenie' = m","\tcolumn 'Metoda analityczna'\n\t\tdataType: string\n\t\tsourceColumn: Metoda analityczna\n\t\tsummarizeBy: none\n\n\tpartition 'Pochodzenie' = m")
    origin=origin.replace("\n\t\t\tin Typed",''',
\t\t\t    Methods = Table.AddColumn(Typed,"Metoda analityczna", each
\t\t\t        if [method] = null then "Brak oznaczenia"
\t\t\t        else if Text.StartsWith([method],"raport_bieżący") then "Raport bieżący"
\t\t\t        else if Text.StartsWith([method],"kolumna_porównawcza") then "Kolumna porównawcza"
\t\t\t        else if Text.Contains([method],"XBRL") then "Kontekst XBRL"
\t\t\t        else if Text.StartsWith([method],"PDF") then "Ekstrakcja PDF"
\t\t\t        else if Text.Contains([method],"różnica") or Text.Contains([method],"FY+YTD") then "Rekonstrukcja z danych narastających"
\t\t\t        else if Text.Contains([method],"TTM") or Text.Contains([method],"suma_4") then "Rekonstrukcja TTM"
\t\t\t        else if Text.Contains([method],"konsolidacji") then "Rozdzielenie konsolidacji"
\t\t\t        else if Text.Contains([method],"kwartał") or Text.Contains([method],"okres_odtworzony") then "Odtworzenie okresu"
\t\t\t        else "Pozostałe przekształcenia", type text)
\t\t\tin Methods''')
    txt(originfile,origin)
path=REPORT/"pages"/ids[8]/"visuals"/ident(ids[8]+"origin")/"visual.json"
d=json.loads(path.read_text(encoding="utf-8"))
d["visual"]["query"]["queryState"]["Category"]["projections"]=[project(c("Pochodzenie","Metoda analityczna"))]
d["visual"]["query"]["sortDefinition"]={"sort":[{"field":project(h("Liczba pozycji"))["field"],"direction":"Descending"}]}
write(path,d)
path=REPORT/"pages"/ids[8]/"visuals"/ident(ids[8]+"detail")/"visual.json"
d=json.loads(path.read_text(encoding="utf-8"))
for field in d["visual"]["query"]["queryState"]["Values"]["projections"]:
    if field["nativeQueryRef"]=="Metoda": field["displayName"]="Identyfikator raportu"
    if field["nativeQueryRef"]=="Kontrola w okresie": field["displayName"]="W okresie"
write(path,d)
print("Wizualizacje końcowe:",sum(1 for _ in (REPORT/"pages").glob("*/visuals/*/visual.json")))
# Present most recent fiscal dates first in the point-in-time filter.
for p in ids:
    path=REPORT/"pages"/p/"visuals"/ident(p+"period")/"visual.json"
    if path.exists():
        d=json.loads(path.read_text(encoding="utf-8"))
        d["visual"]["query"]["sortDefinition"]={"sort":[{"field":project(c("Okres raportowy","Data"))["field"],"direction":"Descending"}]}
        write(path,d)
# Keep the visual quality adjustments reproducible when the report is regenerated.
from polish_report import polish
polish(REPORT)
# Match the native tile and container backgrounds, including the sample labels.
for path in (REPORT / "pages").glob("*/visuals/*/visual.json"):
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    visual_data = data["visual"]
    if visual_data["visualType"] != "cardVisual":
        continue
    background = visual_data["visualContainerObjects"]["background"][0]["properties"]
    background["color"] = fill("#F4F6F9")
    visual_data["objects"]["layout"] = [{
        "properties": {"backgroundShow": lit(False), "cellPadding": lit(0)},
        "selector": {"id": "default"},
    }]
    write(path, data)
