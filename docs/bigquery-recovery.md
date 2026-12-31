# BigQuery recovery procedure

The prior zero-row result is not a verified diagnosis. First query both raw tables independently:

```sql
SELECT COUNT(*) AS raw_daily FROM `YOUR_PROJECT_ID.gold_raw.daily_returns`;
SELECT COUNT(*) AS raw_sessions FROM `YOUR_PROJECT_ID.gold_raw.session_summary`;
```

Expected counts from the actual local CSVs: 1,547 daily rows and 8,038 session rows. If empty, load with explicit schemas, skipped header, zero bad rows and wait for both load jobs to finish before executing 02_cleaning.sql. If nonempty, inspect the jobs' errors and compare raw results against those counts before rebuilding the destination. Then execute the grain, annual, session and tail-risk reconciliations. Benchmark the identical filtered analytical query with cache disabled on unpartitioned versus year-partitioned data and retain real job IDs and bytes processed/billed. Do not treat estimated bytes as actual billed bytes.

