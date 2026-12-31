CREATE OR REPLACE TABLE `{{project}}.gold.session_summary`
PARTITION BY DATE_TRUNC(trade_date, YEAR)
CLUSTER BY session AS
SELECT trade_date, session, minutes, return_bars, valid_session, range_per_hour, rv_per_sqrt_hour
FROM `{{project}}.gold_raw.session_summary`;

CREATE OR REPLACE TABLE `{{project}}.gold.daily_returns`
PARTITION BY DATE_TRUNC(trade_date, YEAR) AS
SELECT trade_date, daily_log_return
FROM `{{project}}.gold_raw.daily_returns`;
