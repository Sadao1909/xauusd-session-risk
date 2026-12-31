WITH prices AS (
  SELECT
    trade_date,
    daily_log_return,
    EXP(SUM(COALESCE(daily_log_return, 0.0)) OVER (
      ORDER BY trade_date ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    )) AS index_value
  FROM `{{project}}.gold.daily_returns_year`
),
with_bands AS (
  SELECT
    daily_log_return,
    index_value,
    MAX(index_value) OVER (
      ORDER BY trade_date ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS running_peak,
    PERCENTILE_CONT(daily_log_return, 0.05) OVER () AS percentile_05
  FROM prices
)
SELECT
  COUNT(*) AS price_days,
  COUNT(daily_log_return) AS return_days,
  STDDEV_SAMP(daily_log_return) * SQRT(252) AS annualized_volatility,
  MIN(SAFE_DIVIDE(index_value, running_peak) - 1) AS maximum_drawdown,
  MAX(percentile_05) AS historical_var_95,
  AVG(IF(daily_log_return <= percentile_05, daily_log_return, NULL)) AS expected_shortfall_95,
  COUNTIF(daily_log_return <= percentile_05) AS tail_observations
FROM with_bands;
