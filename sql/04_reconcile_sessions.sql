SELECT
  session,
  COUNT(*) AS n_days,
  AVG(rv_per_sqrt_hour) AS mean_rv_per_sqrt_hour,
  AVG(range_per_hour) AS mean_range_per_hour
FROM `{{project}}.gold.session_summary_year`
WHERE valid_session
GROUP BY session;
