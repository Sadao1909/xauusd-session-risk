# When gold bid prices moved most

The analysis compares XAUUSD from six years of one-minute HistData bid quotes. It separates intraday session volatility from daily close-to-close tail risk and checks whether findings repeat across 2020–2022 and 2023–2025.

1. **The London–New York overlap led both periods.** It averaged USD 5.94 per troy ounce per quoted hour and 0.295% realized volatility per square root hour over 1,501 session days. Its volatility was 0.314% on 773 days in the first period and 0.274% on 728 days in the second. Use this window as a separate bucket in risk monitoring.
2. **Downside extended beyond the 95% VaR threshold.** The daily fifth-percentile return was −1.57%, with a −2.32% mean across 78 threshold breaches. Annualized volatility was 15.88%, and maximum drawdown against a full-period running peak was −21.43%. Show expected shortfall beside VaR so the tail remains visible.
3. **Calendar patterns varied across periods.** Monthly return signs matched in 7 of 12 months, with Spearman rank correlation −0.30. Every weekday mean was positive in both periods, with a change in the top-ranked weekday. Treat these comparisons as exploratory given the small monthly sample and rising prices over the sample.

The observed data are bid-only. The project reports historical price behavior without an execution-cost model. [HistData format specification](https://www.histdata.com/f-a-q/data-files-detailed-specification/)
