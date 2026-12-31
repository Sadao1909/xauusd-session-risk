"""Cover the first-month boundary independent of the downloaded data."""

import unittest

import pandas as pd

from gold.risk import seasonality
from gold.sessions import verify_dst


class RiskBoundaryTests(unittest.TestCase):
    def test_only_first_sample_month_is_omitted(self) -> None:
        daily = pd.DataFrame({
            "trade_date": pd.to_datetime(["2020-01-02", "2020-01-03", "2020-02-03", "2023-01-02"]),
            "daily_log_return": [float("nan"), 0.01, -0.02, 0.03],
            "regime": ["Before 2023", "Before 2023", "Before 2023", "2023 onward"],
        })
        _, months, _ = seasonality(daily)
        self.assertEqual(list(months[["year", "month"]].itertuples(index=False, name=None)), [(2020, 2), (2023, 1)])

    def test_london_new_york_overlap_respects_both_dst_calendars(self) -> None:
        checks = verify_dst()
        self.assertEqual(sum(case["session"] == "Overlap" for case in checks), 3)
