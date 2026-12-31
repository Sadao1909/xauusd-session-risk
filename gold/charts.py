"""Render aggregate figures without redistributing the underlying quote series."""

from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data/local/summary"
NAVY, BLUE, SLATE, AMBER = "#172B4D", "#2563EB", "#64748B", "#B45309"


def main() -> None:
    output = ROOT / "images"
    output.mkdir(exist_ok=True)
    plt.rcParams.update({
        "font.family": "DejaVu Sans", "text.color": NAVY, "axes.labelcolor": NAVY,
        "xtick.color": SLATE, "ytick.color": SLATE, "axes.spines.top": False,
        "axes.spines.right": False, "axes.spines.left": False, "axes.edgecolor": "#DDE4ED",
        "axes.titleweight": "bold",
    })
    order = ["Asia", "London_Only", "NewYork_Only", "Overlap"]
    sessions = pd.read_csv(DATA/"session_metrics.csv").set_index("session").loc[order]
    seasons = pd.read_csv(DATA/"month_of_year.csv")
    annual = pd.read_csv(DATA/"annual_risk.csv").set_index("year")
    fig, axes = plt.subplots(2, 2, figsize=(13, 8), layout="constrained")
    fig.suptitle("XAUUSD volatility and tail risk, 2020–2025", fontsize=22, fontweight="bold", x=0.02, ha="left")
    for panel, col, title, units, limit, percent in [
        (axes[0,0], "mean_range_per_hour", "Where was hourly range widest?", "USD per oz per quoted hour", 8, False),
        (axes[0,1], "mean_rv_per_sqrt_hour", "Where was normalized volatility highest?",
         "Realized volatility per √hour", 0.0039, True),
    ]:
        marks = panel.barh([name.replace("_", " ") for name in order], sessions[col],
                           color=[SLATE, BLUE, BLUE, AMBER], height=0.50)
        labels = [
            f"{value:.3%} (n={n:,})" if percent else f"{value:.2f} (n={n:,})"
            for value, n in zip(sessions[col], sessions["n_days"], strict=True)
        ]
        panel.bar_label(marks, labels=labels, padding=5, color=NAVY, fontsize=9)
        panel.invert_yaxis()
        panel.set(xlim=(0,limit), xlabel=units)
        panel.set_title(title, loc="left")
        if percent:
            panel.xaxis.set_major_formatter(PercentFormatter(1))
    years = annual.index
    risk = axes[1,0]
    risk.plot(years, annual["annualized_volatility"], color=BLUE, marker="o", label="Annualized volatility")
    risk.plot(years, annual["maximum_drawdown"], color=AMBER, marker="o", label="Within-year max drawdown")
    risk.axhline(0, color="#CACFD7", linewidth=0.8)
    risk.yaxis.set_major_formatter(PercentFormatter(1))
    risk.legend(frameon=False, fontsize=8, loc="lower right")
    risk.set_title("How did annualized risk evolve?", loc="left")
    months = axes[1,1]
    for label, color, offset in [("Before 2023", SLATE, -0.16), ("2023 onward", BLUE, 0.16)]:
        rows = seasons.loc[seasons["regime"].eq(label)].sort_values("month")
        months.bar(rows["month"]+offset, rows["mean_monthly_return"], width=0.29, color=color,
                   label="2020–2022" if offset<0 else "2023–2025")
    months.axhline(0, color="#CACFD7", linewidth=0.8)
    months.set_xticks(range(1, 13))
    months.set(xlabel="Calendar month (3 observations per period, 2 for Jan 2020–2022)")
    months.yaxis.set_major_formatter(PercentFormatter(1))
    months.legend(frameon=False, fontsize=8)
    months.set_title("Did month-of-year returns hold up?", loc="left")
    fig.savefig(output/"findings.png", dpi=150, facecolor="white")
    plt.close(fig)


if __name__ == "__main__":
    main()
