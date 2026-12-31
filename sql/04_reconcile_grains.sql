SELECT
  (SELECT COUNT(*) FROM `{{project}}.gold.session_summary_year`) AS session_rows,
  (SELECT COUNT(DISTINCT TO_JSON_STRING(STRUCT(trade_date, session)))
   FROM `{{project}}.gold.session_summary_year`) AS distinct_session_rows,
  (SELECT COUNT(*) FROM `{{project}}.gold.daily_returns_year`) AS daily_rows,
  (SELECT COUNT(DISTINCT trade_date) FROM `{{project}}.gold.daily_returns_year`) AS distinct_daily_rows,
  (SELECT COUNTIF(valid_session AND (rv_per_sqrt_hour IS NULL OR return_bars < 60))
   FROM `{{project}}.gold.session_summary_year`) AS invalid_eligible_sessions;
