# Metric definitions and limitations

| Artifact | Grain | Contract |
| --- | --- | --- |
| HistData Generic ASCII M1 | One bid OHLC minute and timestamp | Source timestamps use fixed EST. Verify price positivity, OHLC bounds and minute alignment before calculation. |
| Derived session summary | One UTC date and session label | Quote and valid return counts, price range divided by quoted hours, and root sum of squared eligible log returns divided by square root of validated return hours. |
| Derived daily series | One eligible UTC weekday | Last bid close, indexed to 100 at the first eligible close, plus adjacent eligible close-to-close log returns. Require at least 720 quote minutes to exclude stub days. |
| Monthly returns | One UTC calendar year and month | Compound eligible daily log returns and retain daily count. Omit the first month because no prior sampled month-end close is available. |

Tokyo is 09:00–15:00 in Asia/Tokyo, London is 08:00–16:00 in Europe/London, and New York is 08:00–17:00 in America/New_York. The two latter windows create the Overlap. London-only and New York-only use their hours outside the overlap. Session means use UTC weekdays with at least 60 usable return bars. Bars outside the four windows remain available to construct the daily close.

Of 2,080,900 minute rows, 360 were exact duplicates. Cleaning preserved 2,080,540 unique UTC rows. The pipeline removed returns across 2,112 gaps longer than five minutes while keeping their price observations. The largest masked log jump in the audit was 2.23% after a 2,941-minute gap in March 2020. It also logged a −1.80% jump after a 61-minute gap in April 2025. In-window extremes remained in the data. Closing-price daily risk retains price changes across weekends and holidays between eligible closes.

An hourly range is in USD per troy ounce per quoted hour. Realized session volatility is normalized by the square root of the number of valid minute returns divided by 60. Each return belongs to the session containing its ending minute. The reported average weights each eligible session day equally.

Historical 95% VaR uses the linear fifth percentile of eligible daily log returns. Expected shortfall averages returns at or below that threshold. Negative values indicate declines. Annualized volatility multiplies sample daily standard deviation by √252. The rolling dashboard volatility uses 30 trading observations. Full-period drawdown uses the running peak across all eligible dates. The annual comparison resets the peak at the start of each year.

January and July spot checks confirm Overlap starts at 13:00 UTC during the winter and 12:00 UTC during summer. The March check covers the week when US daylight saving has started and UK daylight saving has yet to begin. Historical feed hours and quote density vary. The M1 files contain bid prices and omit the ask, execution costs and reliable volume. This analysis estimates historical price risk and does not test trading profitability. [HistData source details](https://www.histdata.com/f-a-q/data-files-detailed-specification/)
