CREATE OR REPLACE TABLE `{{project}}.gold.session_summary_year`
PARTITION BY RANGE_BUCKET(trade_year, GENERATE_ARRAY(1900, 2200, 1))
CLUSTER BY session AS
SELECT EXTRACT(YEAR FROM trade_date) AS trade_year, trade_date, session, minutes, return_bars, valid_session, range_per_hour, rv_per_sqrt_hour
FROM `{{project}}.gold_raw.session_summary`;

CREATE OR REPLACE TABLE `{{project}}.gold.daily_returns_year`
PARTITION BY RANGE_BUCKET(trade_year, GENERATE_ARRAY(1900, 2200, 1)) AS
SELECT EXTRACT(YEAR FROM trade_date) AS trade_year, trade_date, daily_log_return
FROM `{{project}}.gold_raw.daily_returns`;
