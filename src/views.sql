DROP VIEW IF EXISTS v_quarter_metrics;
DROP VIEW IF EXISTS v_period_metrics;
DROP VIEW IF EXISTS v_metric_candidates;
DROP VIEW IF EXISTS v_company_coverage;
DROP VIEW IF EXISTS v_balance_checks;
DROP VIEW IF EXISTS v_source_conflicts;

CREATE VIEW v_metric_candidates AS
WITH selected_raw AS (
 SELECT f.isin, f.id AS filing_id, f.publication_date, f.fiscal_year, f.fiscal_quarter,
        f.period_start, f.period_end, x.metric, x.metric_kind, x.scope, x.currency,
        min(x.value_base) AS value_base, f.source, 1 AS source_rank
 FROM facts x NOT INDEXED CROSS JOIN filings f ON f.id=x.filing_id
 WHERE f.status='ok' AND f.fiscal_year IS NOT NULL AND f.fiscal_quarter BETWEEN 1 AND 4
   AND x.role='current' AND x.metric IS NOT NULL AND x.value_base IS NOT NULL
 GROUP BY f.isin,f.id,f.publication_date,f.fiscal_year,f.fiscal_quarter,f.period_start,f.period_end,
          x.metric,x.metric_kind,x.scope,x.currency,f.source
 HAVING count(DISTINCT x.value_base)=1
),
selected AS (
 SELECT * FROM selected_raw
 UNION ALL
 SELECT isin,filing_id,publication_date,fiscal_year,fiscal_quarter,period_start,period_end,
        'equity','stock',scope,currency,sum(value_base),source||'_EQUITY_COMPONENTS',1
 FROM selected_raw
 WHERE metric IN ('equity','equity_parent','equity_noncontrolling')
 GROUP BY isin,filing_id,publication_date,fiscal_year,fiscal_quarter,period_start,period_end,scope,currency,source
 HAVING sum(CASE WHEN metric='equity' THEN 1 ELSE 0 END)=0 AND count(DISTINCT metric)=2
),
ixraw AS (
 SELECT f.isin,f.id AS filing_id,f.publication_date,f.fiscal_year,4 AS fiscal_quarter,
        x.context_start AS period_start,x.context_end AS period_end,
        CASE substr(x.concept,instr(x.concept,':')+1)
          WHEN 'Revenue' THEN 'revenue'
          WHEN 'GrossProfit' THEN 'gross_profit_sales'
          WHEN 'ProfitLossFromOperatingActivities' THEN 'operating_income'
          WHEN 'ProfitLossBeforeTax' THEN 'pretax_income'
          WHEN 'ProfitLoss' THEN 'net_income'
          WHEN 'ProfitLossAttributableToOwnersOfParent' THEN 'net_income_parent'
          WHEN 'Assets' THEN 'assets'
          WHEN 'CurrentAssets' THEN 'assets_current'
          WHEN 'NoncurrentAssets' THEN 'assets_noncurrent'
          WHEN 'Equity' THEN 'equity'
          WHEN 'Liabilities' THEN 'liabilities'
          WHEN 'CurrentLiabilities' THEN 'liabilities_current'
          WHEN 'NoncurrentLiabilities' THEN 'liabilities_noncurrent'
          WHEN 'Inventories' THEN 'inventory'
          WHEN 'TradeAndOtherCurrentReceivables' THEN 'receivables'
          WHEN 'TradeAndOtherCurrentPayables' THEN 'payables'
          WHEN 'CashAndCashEquivalents' THEN 'cash'
          WHEN 'CashFlowsFromUsedInOperatingActivities' THEN 'operating_cash_flow'
          WHEN 'CashFlowsFromUsedInInvestingActivities' THEN 'investing_cash_flow'
          WHEN 'CashFlowsFromUsedInFinancingActivities' THEN 'financing_cash_flow'
          WHEN 'PurchaseOfPropertyPlantAndEquipmentIntangibleAssetsOtherThanGoodwillInvestmentPropertyAndOtherNoncurrentAssets' THEN 'capex'
        END AS metric,
        CASE WHEN x.context_start IS NULL THEN 'stock' ELSE 'flow' END AS metric_kind,
        CASE WHEN f.report_type='SRR' THEN 'consolidated' WHEN f.report_type='RR' THEN 'standalone' ELSE coalesce(f.scope,'unknown') END AS scope,
        CASE WHEN x.unit_name LIKE '%:PLN' THEN 'PLN' WHEN x.unit_name LIKE '%:EUR' THEN 'EUR'
            WHEN x.unit_name LIKE '%:USD' THEN 'USD' ELSE NULL END AS currency,
        x.numeric_value AS value_base,'OAM_XBRL' AS source,0 AS source_rank
 FROM filings f JOIN xbrl_facts x ON x.filing_id=f.id
 WHERE f.status='ok' AND f.fiscal_year IS NOT NULL AND f.fiscal_quarter=4
   AND x.numeric_value IS NOT NULL AND x.dimensions='[]' AND x.concept LIKE 'ifrs-full:%'
   AND (substr(x.context_end,1,4)=cast(f.fiscal_year AS TEXT) OR x.context_end=f.period_end)
   AND (x.context_start IS NULL OR julianday(x.context_end)-julianday(x.context_start) BETWEEN 340 AND 390)
), ix AS (
 SELECT isin,filing_id,publication_date,fiscal_year,fiscal_quarter,period_start,period_end,metric,
        metric_kind,scope,currency,min(value_base) value_base,source,source_rank
 FROM ixraw WHERE metric IS NOT NULL AND currency IS NOT NULL
 GROUP BY isin,filing_id,publication_date,fiscal_year,fiscal_quarter,period_start,period_end,metric,
          metric_kind,scope,currency,source,source_rank
 HAVING count(DISTINCT value_base)=1
)
SELECT * FROM selected UNION ALL SELECT * FROM ix;

CREATE VIEW v_period_metrics AS
WITH ranked AS (
 SELECT *,row_number() OVER(PARTITION BY isin,fiscal_year,fiscal_quarter,metric,scope,currency
        ORDER BY publication_date DESC,source_rank,filing_id DESC) AS priority
 FROM v_metric_candidates
)
SELECT isin,filing_id,publication_date,fiscal_year,fiscal_quarter,period_start,period_end,
       metric,metric_kind,scope,currency,value_base,source
FROM ranked WHERE priority=1;

CREATE VIEW v_quarter_metrics AS
SELECT m.isin,m.fiscal_year,m.fiscal_quarter,m.period_start,m.period_end,m.metric,m.metric_kind,m.scope,m.currency,
 m.value_base AS reported_value,
 CASE WHEN m.metric_kind='stock' THEN m.value_base
      WHEN m.metric_kind='flow' AND m.fiscal_quarter=1 THEN m.value_base
      WHEN m.metric_kind='flow' AND m.fiscal_quarter>1 AND prev.value_base IS NOT NULL
       AND m.period_start IS NOT NULL AND m.period_end IS NOT NULL AND prev.period_end IS NOT NULL
       AND m.period_start=prev.period_start
       AND julianday(m.period_end)-julianday(prev.period_end) BETWEEN 70 AND 110
       THEN m.value_base-prev.value_base
      ELSE NULL END AS quarter_value,
 CASE WHEN m.metric_kind='stock' THEN 'balance_snapshot'
      WHEN m.metric_kind='flow' AND m.fiscal_quarter=1 THEN 'first_quarter'
      WHEN m.metric_kind='flow' AND prev.value_base IS NOT NULL AND m.period_start IS NOT NULL
       AND m.period_start=prev.period_start AND julianday(m.period_end)-julianday(prev.period_end) BETWEEN 70 AND 110
       THEN 'cumulative_difference'
      ELSE 'unresolved_period_or_nonadditive' END AS calculation,
 m.filing_id,prev.filing_id AS previous_filing_id,m.publication_date,m.source
FROM v_period_metrics m
LEFT JOIN v_period_metrics prev ON prev.isin=m.isin AND prev.fiscal_year=m.fiscal_year
 AND prev.fiscal_quarter=m.fiscal_quarter-1 AND prev.metric=m.metric AND prev.scope=m.scope
 AND prev.currency IS m.currency;

CREATE VIEW v_company_coverage AS
WITH q AS (SELECT isin,count(*) quote_rows,min(date) first_quote,max(date) last_quote,
           sum(close IS NOT NULL) quote_closes FROM quotes GROUP BY isin),
     f AS (SELECT isin,count(*) catalogued_filings,sum(status='ok') parsed_filings,
           sum(status='pending') pending_filings,sum(status='error') failed_filings,
           sum(status='no_numeric_data') no_numeric_data,
           min(CASE WHEN status='ok' THEN publication_date END) first_financial_publication,
           max(CASE WHEN status='ok' THEN publication_date END) last_financial_publication,
           sum(fact_count) selected_facts,sum(xbrl_count) xbrl_facts FROM filings GROUP BY isin)
SELECT c.isin,c.symbol,c.name,q.quote_rows,q.first_quote,q.last_quote,q.quote_closes,
       f.catalogued_filings,f.parsed_filings,f.pending_filings,f.failed_filings,f.no_numeric_data,
       f.first_financial_publication,f.last_financial_publication,f.selected_facts,f.xbrl_facts
FROM companies c LEFT JOIN q ON q.isin=c.isin LEFT JOIN f ON f.isin=c.isin;

CREATE VIEW v_balance_checks AS
WITH balances AS (
 SELECT isin,fiscal_year,fiscal_quarter,scope,currency,
 max(CASE WHEN metric='assets' THEN value_base END) assets,
 max(CASE WHEN metric='equity' THEN value_base END) equity,
 max(CASE WHEN metric='liabilities' THEN value_base END) liabilities,
 max(CASE WHEN metric='liabilities_current' THEN value_base END) current_liabilities,
 max(CASE WHEN metric='liabilities_noncurrent' THEN value_base END) noncurrent_liabilities
 FROM v_period_metrics WHERE metric_kind='stock' AND currency IS NOT NULL
 GROUP BY isin,fiscal_year,fiscal_quarter,scope,currency
)
SELECT isin,fiscal_year,fiscal_quarter,scope,currency,assets,equity,
 coalesce(liabilities,current_liabilities+noncurrent_liabilities) AS liabilities,
 assets-equity-coalesce(liabilities,current_liabilities+noncurrent_liabilities) AS residual,
 CASE WHEN abs(assets-equity-coalesce(liabilities,current_liabilities+noncurrent_liabilities))<=max(1000,abs(assets)*0.001)
 THEN 'within_tolerance' ELSE 'review' END AS check_status
FROM balances WHERE assets IS NOT NULL AND equity IS NOT NULL
 AND coalesce(liabilities,current_liabilities+noncurrent_liabilities) IS NOT NULL;

CREATE VIEW v_source_conflicts AS
SELECT isin,fiscal_year,fiscal_quarter,scope,currency,metric,publication_date,
       count(DISTINCT source) AS sources,min(value_base) AS min_value,max(value_base) AS max_value
FROM v_metric_candidates
WHERE metric_kind IN ('flow','stock') AND currency IS NOT NULL
GROUP BY isin,fiscal_year,fiscal_quarter,scope,currency,metric,publication_date
HAVING count(DISTINCT source)>1 AND abs(max(value_base)-min(value_base))>max(1000,abs(max(value_base))*0.001);
