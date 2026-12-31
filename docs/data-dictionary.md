# Data dictionary and cleaning log

| Dataset / field | Type | Meaning |
| --- | --- | --- |
| Original minute bar | fixed EST timestamp, numeric OHLC | One bid quote minute; converted to UTC. |
| session_summary.trade_date | DATE | UTC calendar date. |
| session_summary.session | STRING | Asia, London_Only, Overlap, NewYork_Only or Other. |
| session_summary.minutes | INTEGER | Count of retained quoted minutes. |
| session_summary.return_bars | INTEGER | Count of eligible minute log returns. |
| session_summary.valid_session | BOOLEAN | Eligible weekday/session with sufficient return observations. |
| session_summary.range_per_hour | FLOAT64 | Price range in USD/oz divided by quoted hours. |
| session_summary.rv_per_sqrt_hour | FLOAT64 | Root sum of squared eligible log returns divided by sqrt(valid hours). |
| daily_returns.trade_date | DATE | Eligible UTC weekday with at least 720 quotes. |
| daily_returns.daily_log_return | FLOAT64 | Adjacent eligible close-to-close log return; first observation is null. |

| Cleaning operation | Count |
| --- | ---: |
| Input minute bars | 2,080,900 |
| Exact duplicate removals | 360 |
| Invalid OHLC / conflicting timestamps | 0 |
| Retained unique bars | 2,080,540 |
| Gaps over 5 minutes excluded from minute returns | 2,112 |
| Session-date records (all windows) | 8,038 |
| Eligible named session-date records | 6,143 |
| Eligible price dates | 1,547 |
| Daily returns | 1,546 |

See [methodology](methodology.md) and the [source manifest](../data/public/provenance.json). Warehouse inputs are derived, never distributed publicly.
