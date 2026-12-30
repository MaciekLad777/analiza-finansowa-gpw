import sqlite3
import unittest

from financial import determine_units, infer_period, number, metric, row_facts, parse_ixbrl, form_number, pdf_number, apply_verified_unit_overrides
from prices import chart_rows


class FinancialRules(unittest.TestCase):
    def test_explicit_million_header_overrides_thousand_form(self):
        self.assertEqual(determine_units("w tys. PLN w tys. EUR w mln PLN w mln PLN w mln EUR w mln EUR"), ("PLN",1000000))
        self.assertEqual(determine_units("w tys. PLN w tys. EUR w mln PLN/mln EUR"), ("PLN",1000000))
        self.assertEqual(determine_units("w tys. PLN w tys. EUR"), ("PLN",1000))
        self.assertEqual(determine_units("w tys. PLN w tys. EUR w mln PLN lub w mln EUR"), ("PLN",1000000))
        self.assertEqual(determine_units("w tys. PLN w tys. EUR mln PLN mln PLN mln PLN mln PLN"), ("PLN",1000000))

    def test_h1_period_inferred_from_balance_dates(self):
        m={"fiscal_quarter":2,"fiscal_year":2025}
        infer_period(m,"Na 30.06.2025 Na 31.12.2024 Na 30.06.2025 Na 31.12.2024")
        self.assertEqual((m["period_start"],m["period_end"]),("2025-01-01","2025-06-30"))

    def test_standalone_group_is_not_combined(self):
        rows=[(0,{1:"dane dotyczące skonsolidowanego sprawozdania finansowego"}),
              (1,{1:"Przychody ze sprzedaży",2:"1 200",3:"1 000"}),
              (2,{1:"dane dotyczące skróconego sprawozdania finansowego"}),
              (3,{1:"Przychody ze sprzedaży",2:"900",3:"800"})]
        facts,_,_=row_facts("test","selected",rows,{"scope":"consolidated"},"w tys. PLN")
        current=[(f[7],f[13]) for f in facts if f[8]=="current"]
        self.assertEqual(current,[("consolidated",1200000.0),("standalone",900000.0)])

    def test_numeric_locale_and_nonadditive_metrics(self):
        self.assertEqual(number("- 1 051,50"),-1051.5)
        self.assertIsNone(number("-"))
        self.assertEqual(metric("Zysk na jedną akcję"),("eps","ratio"))

    def test_verified_filing_unit_override_is_specific(self):
        rows=[(0,{1:"Przychody ze sprzedaży",2:"141 034 322,00"})]
        facts,_,multiplier=row_facts("OAM:FEA0935B32E455D6C1258DE00028A5E3","selected",rows,{"scope":"standalone"},"w tys. PLN")
        self.assertEqual((multiplier,facts[0][13]),(1,141034322.0))
        facts,_,multiplier=row_facts("test","selected",rows,{"scope":"standalone"},"w tys. PLN")
        self.assertEqual((multiplier,facts[0][13]),(1000,141034322000.0))

    def test_verified_primary_pln_headers_preserve_eur_columns(self):
        rows = [(0, {1:"Przychody ze sprzedaży", 2:"198 988", 3:"165 342", 4:"42 860", 5:"36 361"})]
        for filing_id in ("GPW:359777", "OAM:1C96365F9635407BC12582F8000AF182",
                          "GPW:403314", "OAM:6D65F8E1E5536426C125899F006D0480",
                          "GPW:403315", "OAM:6488F9D7867049D3C12588AA002183CA",
                          "GPW:359781", "OAM:9CC074DF58E4C946C12585DF001F280E"):
            facts, currency, multiplier = row_facts(filing_id, "selected", rows, {"scope":"consolidated"}, "w tys. w tys. EUR")
            self.assertEqual((currency, multiplier), ("PLN", 1000))
            by_role = {fact[8]: (fact[9], fact[13]) for fact in facts}
            self.assertEqual(by_role["current"], ("PLN", 198988000.0))
            self.assertEqual(by_role["current_eur"], ("EUR", 42860000.0))

    def test_sales_revenue_excludes_other_operating_revenue_and_operating_total(self):
        self.assertEqual(metric("Przychody ze sprzedaży"), ("revenue", "flow"))
        self.assertEqual(metric("IV. Pozostałe przychody operacyjne"), ("other_operating_revenue", "flow"))
        self.assertEqual(metric("Suma przychodów z działalności operacyjnej"), ("operating_revenue_total", "flow"))

    def test_verified_xbrl_scale_preserves_other_units(self):
        xml=b'''<root><unit id="pln"><measure>iso4217:PLN</measure></unit>
        <unit id="shares"><measure>xbrli:shares</measure></unit>
        <nonFraction unitRef="pln" scale="0" name="ifrs-full:Revenue">783 369</nonFraction>
        <nonFraction unitRef="shares" scale="0" name="NumberOfShares">100</nonFraction></root>'''
        facts=parse_ixbrl("OAM:88493144FF823B5BC1258C5E005647DE","test",xml)
        self.assertEqual([(r[11],r[12]) for r in facts],[(783369000.0,3),(100.0,0)])
        original=parse_ixbrl("test","test",xml)
        self.assertEqual(original[0][11],783369.0)
        inverse=xml.replace(b'scale="0" name="ifrs-full:Revenue">783 369',b'scale="3" name="ifrs-full:Revenue">4 284 401,96')
        facts=parse_ixbrl("OAM:08698EEC610A440FC1258C5B005EBE96","test",inverse)
        self.assertEqual((facts[0][11],facts[0][12]),(4284401.96,0))

    def test_declared_comma_decimal_and_verified_form_grouping(self):
        rows = [(0, {1: "Przychody ze sprzedaży", 2: "194.268"})]
        facts, _, _ = row_facts("GPW:111050", "selected", rows, {}, "w tys. PLN")
        self.assertEqual(facts[0][13], 194268000)
        facts, _, _ = row_facts("test", "selected", rows, {}, "w tys. PLN")
        self.assertEqual(facts[0][13], 194268)
        self.assertEqual(form_number("GPW:302008", "3,620.0", "flow"), 3620)
        self.assertEqual(form_number("OAM:41AD09741412AB30C125812400173672", "(13.006)", "flow"), -13006)
        self.assertEqual(form_number("test", "(13.006)", "flow"), -13.006)
        self.assertEqual(form_number("GPW:112290", "1 266,137", "flow"), 1266137)
        multi = [(0, {1: "Przychody ze sprzedaży", 2: "1.234.567", 3: "1.100.000"}),
                 (1, {1: "Aktywa razem", 2: "195.222", 3: "190.000"})]
        facts, _, _ = row_facts("new", "selected", multi, {}, "w tys. PLN")
        self.assertEqual([f[13] for f in facts], [1234567000, 1100000000, 195222000, 190000000])
        xml = b'''<root><unit id="u"><measure>iso4217:PLN</measure></unit>
        <nonFraction unitRef="u" scale="6" format="ixt:num-comma-decimal"
          sign="-" name="ifrs-full:Revenue">95.964</nonFraction></root>'''
        self.assertEqual(parse_ixbrl("test", "test", xml)[0][11], -95964000000)

    def test_verified_yoy_formats_and_mixed_currencies(self):
        rows = [(0, {1: "Przychody ze sprzedaży", 2: "18 324 694", 3: "21 483 967", 4: "4 348,579"})]
        facts, _, multiplier = row_facts("GPW:191400", "selected", rows, {}, "zł w tys. EUR")
        self.assertEqual(multiplier, 1)
        self.assertEqual([(r[9], r[10], r[13]) for r in facts],
                         [("PLN", 1, 18324694.0), ("PLN", 1, 21483967.0), ("EUR", 1000, 4348579.0)])
        self.assertEqual(form_number("GPW:473418", "(52,784.5)", "flow"), -52784.5)
        self.assertEqual(pdf_number("OAM:8B4C356301A2DD85C1257F00001BE3DA", "20.872"), 20872)
        self.assertEqual(pdf_number("OAM:8B4C356301A2DD85C1257F00001BE3DA", "13"), 13)
        self.assertEqual(metric("Kapitał własny przypisany udziałom niedającym kontroli"),
                         ("equity_noncontrolling", "stock"))
        facts, _, _ = row_facts("test", "selected", [(0, {1:"Kapitał własny", 2:"42,1%"})], {}, "w tys. PLN")
        self.assertIsNone(facts[0][13])

    def test_scale_migration_is_idempotent(self):
        db = sqlite3.connect(":memory:")
        db.executescript("""
            CREATE TABLE filings (id TEXT, currency TEXT, unit_multiplier INTEGER, period_start TEXT);
            CREATE TABLE facts (
                filing_id TEXT, sheet TEXT, row_no INTEGER, column_no INTEGER,
                raw_value TEXT, metric_kind TEXT, currency TEXT, role TEXT,
                numeric_value REAL, value_base REAL, unit_multiplier INTEGER,
                metric TEXT, label TEXT
            );
            CREATE TABLE pdf_statement_rows (
                filing_id TEXT, document TEXT, page INTEGER, row_no INTEGER,
                column_no INTEGER, raw_value TEXT, numeric_value REAL, statement TEXT
            );
            CREATE TABLE xbrl_facts (
                filing_id TEXT, document TEXT, ordinal INTEGER, raw_value TEXT,
                numeric_value REAL, scale INTEGER, format TEXT, unit_name TEXT
            );
            INSERT INTO xbrl_facts VALUES
              ('OAM:ED27864D0A6964DCC1258AED005A8380','x',1,'803 219',803219,0,'ixt:num-comma-decimal','iso4217:PLN'),
              ('OAM:DEC37CEBF7624F02C1258AEF005D7A4C','x',2,'1 130 608,85',-1130608850,3,'ixt:num-comma-decimal','iso4217:PLN'),
              ('test','x',3,'95.964',95964000,6,'ixt:num-comma-decimal','iso4217:PLN');
        """)
        apply_verified_unit_overrides(db)
        first = db.execute("SELECT numeric_value,scale FROM xbrl_facts ORDER BY ordinal").fetchall()
        apply_verified_unit_overrides(db)
        second = db.execute("SELECT numeric_value,scale FROM xbrl_facts ORDER BY ordinal").fetchall()
        self.assertEqual(first, second)
        self.assertEqual(first, [(803219000,3),(-1130608.85,0),(95964000000,6)])
        db.close()

    def test_zero_prices_are_missing(self):
        rows=chart_rows({"isin":"TEST","data":[{"t":1797548400,"o":0,"h":0,"l":0,"c":0,"v":42}]})
        self.assertEqual(rows[0][1],"2026-12-18")
        self.assertIsNone(rows[0][5]);self.assertEqual(rows[0][6],42)


if __name__=="__main__":unittest.main()
