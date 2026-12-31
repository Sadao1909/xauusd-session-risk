# BigQuery recovery and verification

On 2026-12-31 the existing raw tables contained 1,547 daily rows and 8,038 session rows while the transformed tables contained zero rows. The original DATE_TRUNC(trade_date, YEAR) partitions had 5,184,000,000 ms (60 days) expiration, making historical partitions immediately eligible for expiration. Re-running the original CTAS reproduced the zero-row result.

The corrected SQL uses RANGE_BUCKET on the explicit trade_year integer field; integer-range partitions do not support partition expiration. The new tables have the _year suffix, preserving the pre-existing objects. The sandbox table-level expiration still applies, so rebuild from raw inputs when needed.

Run the warehouse module as described in the README. It verifies raw counts before transformation, validates unique grain and eligible session integrity, reconciles period/annual/session aggregates, and compares cache-off queries against an unpartitioned temporary reference with the same year and date filters.

The live result and job IDs are in [bigquery-evidence.json](bigquery-evidence.json). No row-level records or credentials are published. Reference: [BigQuery partition expiration documentation](https://docs.cloud.google.com/bigquery/docs/managing-partitioned-tables).
