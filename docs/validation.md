# Validation evidence

| Gate | Evidence |
| --- | --- |
| Source provenance | Six official HistData XAUUSD Generic ASCII M1 archives; all six SHA-256 hashes matched the [manifest](../data/public/provenance.json) during the 2026-12-31 rerun. |
| Cleaning audit | 2,080,900 raw minute bars; 360 exact duplicates; 2,112 gaps over five minutes; no conflicting timestamps after deduplication. Winter, summer and March DST mismatch checks recorded in the manifest. |
| Python rerun | Full pipeline executed with Python 3.14.6, pandas 3.0.3 and NumPy 2.4.6; all aggregate outputs and provenance matched byte-for-byte. Both session-row CSVs reconciled after sorting by date/session (8,038 rows each, absolute tolerance 1e-12). Pytest: 2 passed. |
| BigQuery | Live BigQuery US sandbox run completed. Raw load reused and verified: 1,547 daily rows and 8,038 session rows. Old date partitions had 60-day expiration and zero rows. Integer-range year partitions retained all records (no duplicate grain or invalid eligible session). Full-period, six annual and four session result rows reconciled against Python (atol 1e-10). Cache-off 2025 query processed 278,865 vs 46,581 bytes (83.30% reduction); both jobs reported 10,485,760 billed bytes. [Actual job evidence](bigquery-evidence.json). |
| Power BI Desktop | Prior native import and slicer check: Overlap returned 1,501 session days, USD 5.94 hourly range and 0.295% normalized RV; 2023 onward returned 728 days and 0.274%. Prior native DAX Query View matched 11 Python reference values at tolerance 1e-9. [Query](../dashboard/validation.dax), [result capture](../images/03_dax_validation.png). |
| Final Desktop version | Calendar endpoint corrected to 2025-12-31 in both source and saved Desktop model. Final refresh, visual rendering, slicers, and native PBIX/PDF exports are pending; UI access was unavailable during this review. |

The public PBIP is a data-free source project. Rebuild local data with the instructions in the README. The previous validation screenshot is evidence of the earlier DAX run, not evidence of a new run.

Unsigned GitHub REST request returned the repository name, public visibility and main branch from Cloud Shell.
