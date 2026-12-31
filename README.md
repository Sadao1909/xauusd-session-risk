# XAUUSD session volatility and tail risk

Market risk analysts need to know when gold bid prices tend to move most, how large historical tail losses were, and whether calendar patterns carry into another period. This study uses six complete annual HistData Generic ASCII M1 archives, covering 2020–2025, and compares 2020–2022 with 2023–2025.

## Findings

| Evidence | How to use it |
| --- | --- |
| The **London–New York overlap** had the widest hourly range at **USD 5.94 per troy ounce per quoted hour** and the highest realized volatility at **0.295% per √hour** (1,501 session days). It ranked first in both periods. | Break out this window when reviewing intraday risk. Use quote coverage and session counts when comparing windows. |
| Over **1,546 daily returns**, annualized volatility was **15.88%**, peak-to-trough drawdown was **−21.43%**, historical 95% VaR was **−1.57%**, and expected shortfall was **−2.32%** (78 returns in the tail). | Include the tail mean alongside the percentile when describing downside scenarios. Keep quote coverage and the sample interval visible. |
| The sign of average monthly returns agreed in **7 of 12 months** across the two periods. Month rankings had Spearman **−0.30**. The highest mean weekday shifted from Wednesday to Thursday despite all five average weekday returns being positive in both periods. | Treat the calendar breakdown as exploratory. Month-of-year estimates use two or three observations per period, and rankings changed. |

![Aggregate session and risk findings](images/findings.png)

## Data and publishing terms

HistData supplies bid-only OHLC bars in fixed EST (UTC−5 throughout the year). The six annual source pages and observed archive SHA-256 checksums are in [the provenance record](data/public/provenance.json). I found a free-download offer and technical format specification and found no explicit license for republishing the archives or quote rows. The public project includes code, aggregate results and rendered analysis. Acquire the original ZIPs through the provider's annual download pages. [HistData data specification](https://www.histdata.com/f-a-q/data-files-detailed-specification/) · [HistData FAQ](https://www.histdata.com/f-a-q/)

## Power BI report preview

The following are static page captures rendered from the native Power BI PDF export; interactive matrices can be scrolled in Desktop to see the remaining columns and months.

![Sessions page](images/native-dashboard-1.png)

![Risk and seasonality page](images/native-dashboard-2.png)

## Reproduce

Use Python 3.14 and save the six official annual XAUUSD Generic ASCII ZIPs for 2020–2025 under `data/raw/`. The program verifies the archive contents and accepts the official year suffix with or without a separating underscore. Compare local hashes to the provenance record before comparing figures.

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe -m gold
.venv\Scripts\python.exe -m gold.charts
.venv\Scripts\python.exe dashboard/build.py --snapshot --destination data/local/desktop
```

Open `data/local/desktop/Gold.pbip` in Power BI Desktop and refresh. The editable source project under `dashboard/` also supports refresh after setting its `DataFolder` Power Query parameter to the local summary directory. The default source project uses no embedded price or return history.

To reproduce the BigQuery checks, use a private Google Cloud project and Application Default Credentials. The uploader sends derived session statistics and daily log returns. It avoids quote files and raw OHLC prices. [BigQuery authentication](https://docs.cloud.google.com/bigquery/docs/authentication/getting-started)

```powershell
.venv\Scripts\python.exe -m gold.warehouse --project YOUR_PROJECT_ID --location YOUR_BIGQUERY_LOCATION
```

[Methodology](docs/methodology.md) · [Executive brief](docs/executive-brief.md) · [Validation](docs/validation.md)

## Verification status

Python was rerun on 2026-12-31 and reproduces the published aggregates. BigQuery live reconciliation and cache-off partition benchmark passed. On 2026-12-31, the reviewed Power BI Desktop model refreshed successfully, both report pages rendered, session and year-group slicers reacted correctly, and all 11 DAX checks matched Python at absolute tolerance 1e-9. The native PBIX and two-page PDF were exported for local use. The repository intentionally excludes raw archives, row-level derived inputs, embedded snapshots and private learning materials. See [data dictionary and cleaning log](docs/data-dictionary.md).


### BigQuery validation

The US sandbox uses integer-range year partitions on trade_year (clustered by session for the session table). This preserves historical partitions despite the sandbox 60-day date-partition expiry. Both raw tables were verified before transformation; all 8,038 session rows and 1,547 daily observations were retained. Full-period, six annual and four session metrics reconciled with Python. The 2025 query processed 278,865 unpartitioned bytes versus 46,581 partitioned bytes (83.30% reduction); both jobs reported 10,485,760 billed bytes, so no billed-byte savings are claimed. See [actual job evidence](docs/bigquery-evidence.json) and [recovery notes](docs/bigquery-recovery.md).
