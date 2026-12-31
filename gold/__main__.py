"""Build the XAUUSD historical analysis from official local archives."""

import argparse
import json
from pathlib import Path

import pandas as pd

from gold.risk import annual_metrics, daily_risk, risk_metrics, seasonality, session_metrics
from gold.sessions import clean_bars, daily_sessions
from gold.source import read_archives

START, SPLIT, END = 2020, 2023, 2025


def write_csv(frame: pd.DataFrame, path: Path) -> None:
    frame.to_csv(path, index=False, float_format="%.17g")


def run(raw: Path, output: Path, start: int, split: int, end: int) -> None:
    if split - start < 2 or end - split < 1:
        raise ValueError("Choose two regimes with at least two years each.")
    output.mkdir(parents=True, exist_ok=True)
    rows, manifest = read_archives(raw, tuple(range(start, end + 1)))
    bars, jumps, profile = clean_bars(rows)
    session_rows = daily_sessions(bars)
    session_rows = session_rows[session_rows["trade_date"].dt.year.between(start, end)].copy()
    risk = daily_risk(bars, start, end, split)
    per_session, session_weekday = session_metrics(session_rows, split)
    weekday, monthly, average_months = seasonality(risk)
    annual = annual_metrics(risk)

    weekday_pairs = weekday.pivot(index="weekday", columns="regime", values="mean_daily_log_return")
    month_pairs = average_months.pivot(index="month", columns="regime", values="mean_monthly_return")
    session_pairs = (
        session_weekday.assign(rv_weighted=lambda x: x["n_days"] * x["mean_rv_per_sqrt_hour"])
        .groupby(["regime", "session"], as_index=False).agg(
            n_days=("n_days", "sum"), rv_weighted=("rv_weighted", "sum"),
        ).assign(mean_rv_per_sqrt_hour=lambda x: x["rv_weighted"] / x["n_days"])
    )
    stats = {
        "years": [start, end],
        "split_year": split,
        "full_period_risk": risk_metrics(risk),
        "weekday_return_sign_agreement": int((weekday_pairs.prod(axis=1) > 0).sum()),
        "weekday_return_categories": len(weekday_pairs),
        "monthly_return_sign_agreement": int((month_pairs.prod(axis=1) > 0).sum()),
        "monthly_return_categories": len(month_pairs),
        "mean_month_return_rank_correlation": float(month_pairs.corr(method="spearman").iloc[0, 1]),
        "top_rv_session_by_regime": {
            str(group): str(frame.loc[frame["mean_rv_per_sqrt_hour"].idxmax(), "session"])
            for group, frame in session_pairs.groupby("regime", sort=True)
        },
    }

    # BQ inputs contain derived metrics only, with no quotes or raw prices.
    for name, frame in {
        "warehouse_daily": risk[["trade_date", "daily_log_return"]],
        "warehouse_sessions": session_rows[[
            "trade_date", "session", "minutes", "return_bars", "valid_session",
            "range_per_hour", "rv_per_sqrt_hour",
        ]],
        "daily_risk": risk.drop(columns=["close"]),
        "daily_sessions": session_rows.drop(columns=["session_high", "session_low"]),
        "session_metrics": per_session,
        "session_weekday": session_weekday,
        "session_regime": session_pairs,
        "annual_risk": annual,
        "weekday_returns": weekday,
        "monthly_returns": monthly,
        "month_of_year": average_months,
        "gap_audit": jumps,
    }.items():
        write_csv(frame, output / f"{name}.csv")
    (output / "provenance.json").write_text(
        json.dumps({"archives": manifest, "profile": profile}, indent=2) + "\n", encoding="utf-8",
    )
    (output / "results.json").write_text(json.dumps(stats, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(stats, indent=2))
    print(per_session.to_string(index=False))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", type=Path, default=Path("data/raw"))
    parser.add_argument("--output", type=Path, default=Path("data/local/summary"))
    parser.add_argument("--start-year", type=int, default=START)
    parser.add_argument("--split-year", type=int, default=SPLIT)
    parser.add_argument("--end-year", type=int, default=END)
    args = parser.parse_args()
    run(args.raw, args.output, args.start_year, args.split_year, args.end_year)


if __name__ == "__main__":
    main()
