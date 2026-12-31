"""Quantify daily tail risk, drawdowns, and recurrence across two year groups."""

import numpy as np
import pandas as pd

MIN_DAILY_MINUTES = 720
ROLLING_TRADING_DAYS = 30
ANNUALIZATION = 252
PERCENTILE = 0.05
WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"]


def regime(dates: pd.Series, split: int) -> pd.Series:
    return pd.Series(np.where(dates.dt.year.lt(split), f"Before {split}", f"{split} onward"), index=dates.index)


def daily_risk(bars: pd.DataFrame, start: int, end: int, split: int) -> pd.DataFrame:
    close = bars.groupby("trade_date", as_index=False, sort=True).agg(
        close=("close", "last"), quote_minutes=("utc", "size"),
    )
    keep = (
        close["trade_date"].dt.dayofweek.lt(5) & close["quote_minutes"].ge(MIN_DAILY_MINUTES)
        & close["trade_date"].dt.year.between(start, end)
    )
    series = close.loc[keep].reset_index(drop=True)
    series["daily_log_return"] = np.log(series["close"]).diff()
    series["price_index"] = 100 * series["close"] / series["close"].iloc[0]
    series["drawdown"] = series["price_index"] / series["price_index"].cummax() - 1
    series["rolling_30d_vol"] = (
        series["daily_log_return"].rolling(ROLLING_TRADING_DAYS).std() * np.sqrt(ANNUALIZATION)
    )
    series["regime"] = regime(series["trade_date"], split)
    return series


def risk_metrics(frame: pd.DataFrame) -> dict[str, float | int]:
    returns = frame["daily_log_return"].dropna()
    threshold = returns.quantile(PERCENTILE, interpolation="linear")
    tail = returns[returns.le(threshold)]
    return {
        "price_days": len(frame),
        "return_days": len(returns),
        "annualized_volatility": float(returns.std() * np.sqrt(ANNUALIZATION)),
        "maximum_drawdown": float(frame["drawdown"].min()),
        "historical_var_95": float(threshold),
        "expected_shortfall_95": float(tail.mean()),
        "tail_observations": len(tail),
    }


def annual_metrics(daily: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for year, frame in daily.groupby(daily["trade_date"].dt.year):
        within = frame.assign(drawdown=frame["price_index"] / frame["price_index"].cummax() - 1)
        rows.append({"year": int(year), **risk_metrics(within)})
    return pd.DataFrame(rows)


def session_metrics(sessions: pd.DataFrame, split: int) -> tuple[pd.DataFrame, pd.DataFrame]:
    frame = sessions.loc[sessions["valid_session"]].copy()
    frame["regime"] = regime(frame["trade_date"], split)
    frame["weekday"] = frame["trade_date"].dt.day_name()
    groups = {"n_days": ("trade_date", "size"), "mean_rv_per_sqrt_hour": ("rv_per_sqrt_hour", "mean"),
              "mean_range_per_hour": ("range_per_hour", "mean")}
    overall = frame.groupby("session", as_index=False).agg(**groups)
    weekdays = frame.groupby(["regime", "weekday", "session"], as_index=False).agg(**groups)
    return overall, weekdays


def seasonality(daily: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    frame = daily[daily["daily_log_return"].notna()].copy()
    frame["weekday"] = frame["trade_date"].dt.day_name()
    frame["year"] = frame["trade_date"].dt.year
    frame["month"] = frame["trade_date"].dt.month
    weekdays = frame.groupby(["regime", "weekday"], as_index=False).agg(
        n_days=("daily_log_return", "size"), mean_daily_log_return=("daily_log_return", "mean"),
    )
    monthly = frame.groupby(["regime", "year", "month"], as_index=False).agg(
        n_days=("daily_log_return", "size"), monthly_log_return=("daily_log_return", "sum"),
    )
    # The first eligible close has no prior month-end close in the sample.
    first = daily["trade_date"].min()
    monthly = monthly.loc[~(monthly["year"].eq(first.year) & monthly["month"].eq(first.month))]
    monthly = monthly.sort_values(["year", "month"]).reset_index(drop=True)
    monthly["monthly_return"] = np.expm1(monthly["monthly_log_return"])
    averages = monthly.groupby(["regime", "month"], as_index=False).agg(
        n_months=("monthly_return", "size"), n_days=("n_days", "sum"),
        mean_monthly_return=("monthly_return", "mean"),
    )
    return weekdays, monthly, averages
