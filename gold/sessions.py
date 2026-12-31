"""Create time-zone aware session measures and a private gap audit."""

import numpy as np
import pandas as pd

from gold.source import PRICE

SESSIONS = ("Asia", "London_Only", "Overlap", "NewYork_Only", "Other")
MIN_SESSION_BARS = 60
MAX_GAP_MINUTES = 5


def in_local_hours(utc: pd.Series, zone: str, start: int, end: int) -> pd.Series:
    hour = utc.dt.tz_convert(zone).dt.hour
    return (hour >= start) & (hour < end)


def label_sessions(utc: pd.Series) -> np.ndarray:
    london = in_local_hours(utc, "Europe/London", 8, 16)
    n_york = in_local_hours(utc, "America/New_York", 8, 17)
    tokyo = in_local_hours(utc, "Asia/Tokyo", 9, 15)
    return np.select(
        [london & n_york, london, n_york, tokyo],
        ["Overlap", "London_Only", "NewYork_Only", "Asia"],
        default="Other",
    )


def verify_dst() -> list[dict[str, str]]:
    cases = {
        "2024-01-15 12:59": "London_Only", "2024-01-15 13:00": "Overlap",
        "2024-01-15 16:00": "NewYork_Only", "2024-07-15 11:59": "London_Only",
        "2024-07-15 12:00": "Overlap", "2024-07-15 15:00": "NewYork_Only",
        "2024-03-15 12:00": "Overlap",
    }
    times = pd.Series(pd.to_datetime(list(cases), utc=True))
    labels = label_sessions(times)
    if list(labels) != list(cases.values()):
        raise RuntimeError("London/New York session boundary check failed.")
    return [
        {
            "utc": ts.isoformat(),
            "london": ts.tz_convert("Europe/London").isoformat(),
            "new_york": ts.tz_convert("America/New_York").isoformat(),
            "session": label,
        }
        for ts, label in zip(times, labels, strict=True)
    ]


def clean_bars(raw: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, object]]:
    prices = raw[PRICE]
    invalid = ((prices <= 0) | ~np.isfinite(prices)).any(axis=1)
    malformed = raw["high"].lt(prices.max(axis=1)) | raw["low"].gt(prices.min(axis=1))
    if invalid.any() or malformed.any():
        raise ValueError(f"Found {invalid.sum()} nonpositive/nonfinite bars and {malformed.sum()} invalid OHLC bounds.")
    bars = raw.drop_duplicates().sort_values("utc", kind="stable").reset_index(drop=True)
    repeated = bars["utc"].duplicated()
    if repeated.any():
        raise ValueError(f"Found {repeated.sum()} conflicting UTC timestamps after exact deduplication.")
    bars["trade_date"] = bars["utc"].dt.tz_localize(None).dt.normalize()
    bars["session"] = label_sessions(bars["utc"])
    bars["gap_minutes"] = bars["utc"].diff().dt.total_seconds().div(60)
    returns = np.log(bars["close"]).diff()
    eligible = bars["gap_minutes"].gt(0) & bars["gap_minutes"].le(MAX_GAP_MINUTES)
    bars["log_return"] = returns.where(eligible)
    bars["squared_return"] = bars["log_return"].pow(2)
    jumps = bars[["utc", "gap_minutes", "session"]].assign(log_return=returns, masked=~eligible)
    jumps["absolute_log_return"] = jumps["log_return"].abs()
    masked_jumps = jumps[jumps["masked"] & jumps["log_return"].notna()]
    largest_jumps = pd.concat(
        [masked_jumps.nlargest(15, "absolute_log_return"),
         jumps.loc[eligible].nlargest(15, "absolute_log_return")],
        ignore_index=True,
    )
    profile = {
        "raw_minute_rows": len(raw),
        "valid_minute_rows": len(bars),
        "exact_duplicate_rows": len(raw) - len(bars),
        "conflicting_timestamp_rows": 0,
        "nonpositive_or_invalid_ohlc_rows": 0,
        "gaps_over_five_minutes": int(bars["gap_minutes"].gt(MAX_GAP_MINUTES).sum()),
        "maximum_gap_minutes": int(bars["gap_minutes"].max()),
        "first_utc": bars["utc"].min().isoformat(),
        "last_utc": bars["utc"].max().isoformat(),
        "dst_verification": verify_dst(),
    }
    return bars, largest_jumps, profile


def daily_sessions(bars: pd.DataFrame) -> pd.DataFrame:
    by_session = bars.groupby(["trade_date", "session"], sort=True)
    summary = by_session.agg(
        session_high=("high", "max"), session_low=("low", "min"),
        minutes=("utc", "size"), return_bars=("log_return", "count"),
        squared_return_sum=("squared_return", "sum"), last_utc=("utc", "max"),
    ).reset_index()
    summary["session_rv"] = np.sqrt(summary["squared_return_sum"]).where(summary["return_bars"].gt(0))
    summary["range_per_hour"] = (summary["session_high"] - summary["session_low"]) / (summary["minutes"] / 60)
    summary["rv_per_sqrt_hour"] = summary["session_rv"] / np.sqrt(summary["return_bars"] / 60).replace(0, np.nan)
    summary["valid_session"] = (
        summary["session"].ne("Other") & summary["return_bars"].ge(MIN_SESSION_BARS)
        & summary["trade_date"].dt.dayofweek.lt(5)
    )
    return summary
