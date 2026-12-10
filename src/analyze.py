#!/usr/bin/env python3
"""Analyse Nepal Rastra Bank (NRB) forex rates saved by ``fetch_rates.py``.

What it computes, from the tidy CSV in ``data/``:
  1. USD/NPR daily buy-sell spread (NPR and % of the buy rate)
  2. Currencies ranked by sell rate on the latest date
  3. 7-day simple moving average (SMA) of the USD/NPR sell rate
  4. Volatility: standard deviation of daily % changes in the USD/NPR
     sell rate, plus the same for EUR and GBP
  5. Biggest single-day movers in the window

Outputs (in the project ``output/`` folder):
  * ``summary.csv``  -- one row per currency: latest rates, change over the
    window, average spread, volatility
  * ``usd_npr_trend.png`` -- USD/NPR sell rate with its 7-day moving average
  * ``top_currencies.png`` -- bar chart of the 10 highest sell rates
    (per 1 unit) on the latest date
  * a printed summary table

Usage:
    python src/analyze.py                                   # latest CSV in data/
    python src/analyze.py --csv data/nrb_forex_rates_....csv
"""

import argparse
from pathlib import Path

import matplotlib
import matplotlib.pyplot as plt
import pandas as pd

matplotlib.use("Agg")

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"
OUTPUT_DIR = PROJECT_ROOT / "output"


def load_latest_csv(explicit: str | None) -> pd.DataFrame:
    if explicit:
        path = Path(explicit)
    else:
        csvs = sorted(DATA_DIR.glob("nrb_forex_rates_*.csv"))
        if not csvs:
            raise SystemExit(
                "No rates CSV found in data/. Run: python src/fetch_rates.py"
            )
        path = csvs[-1]
    print(f"Loading {path}")
    df = pd.read_csv(path, parse_dates=["date"])
    return df.sort_values(["currency", "date"]).reset_index(drop=True)


def usd_spread(df: pd.DataFrame) -> pd.DataFrame:
    """Daily USD/NPR buy-sell spread, in NPR and as % of the buy rate."""
    usd = df[df["currency"] == "USD"].copy()
    usd["spread_npr"] = usd["sell_per_unit_npr"] - usd["buy_per_unit_npr"]
    usd["spread_pct"] = usd["spread_npr"] / usd["buy_per_unit_npr"] * 100
    return usd


def currency_summary(df: pd.DataFrame) -> pd.DataFrame:
    """One row per currency: latest rates, window change, spread, volatility."""
    rows = []
    for code, group in df.groupby("currency"):
        group = group.sort_values("date")
        sell = group["sell_per_unit_npr"]
        first, last = sell.iloc[0], sell.iloc[-1]
        daily_change_pct = sell.pct_change() * 100
        rows.append(
            {
                "currency": code,
                "name": group["currency_name"].iloc[0],
                "latest_date": group["date"].iloc[-1].date().isoformat(),
                "latest_buy_npr": round(group["buy_per_unit_npr"].iloc[-1], 2),
                "latest_sell_npr": round(last, 2),
                "first_sell_npr": round(first, 2),
                "change_npr": round(last - first, 2),
                "change_pct": round((last - first) / first * 100, 2),
                "avg_spread_npr": round(
                    (group["sell_per_unit_npr"] - group["buy_per_unit_npr"]).mean(), 4
                ),
                "volatility_pct": round(daily_change_pct.std(), 3),
                "max_daily_move_pct": round(daily_change_pct.abs().max(), 2),
            }
        )
    summary = pd.DataFrame(rows)
    return summary.sort_values("latest_sell_npr", ascending=False).reset_index(drop=True)


def plot_usd_trend(usd: pd.DataFrame, path: Path) -> None:
    usd = usd.copy()
    usd["sma_7d"] = usd["sell_per_unit_npr"].rolling(7).mean()
    fig, ax = plt.subplots(figsize=(10, 5))
    ax.plot(usd["date"], usd["sell_per_unit_npr"], marker="o", linewidth=2,
            label="USD/NPR sell rate")
    ax.plot(usd["date"], usd["sma_7d"], linewidth=2, linestyle="--",
            label="7-day moving average")
    ax.set_title("USD/NPR Sell Rate — Nepal Rastra Bank")
    ax.set_xlabel("Date")
    ax.set_ylabel("NPR per 1 USD")
    ax.legend()
    ax.grid(alpha=0.3)
    fig.autofmt_xdate(rotation=30)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)
    print(f"Saved chart: {path}")


def plot_top_currencies(summary: pd.DataFrame, path: Path) -> None:
    top = summary.head(10).iloc[::-1]  # ascending, so largest bar is on top
    fig, ax = plt.subplots(figsize=(10, 5))
    ax.barh(top["currency"], top["latest_sell_npr"])
    for i, value in enumerate(top["latest_sell_npr"]):
        ax.text(value + 3, i, f"{value:,.2f}", va="center")
    ax.set_title(f"Highest NPR Sell Rates per 1 Unit — {summary['latest_date'].iloc[0]}")
    ax.set_xlabel("NPR per 1 unit of currency")
    ax.grid(axis="x", alpha=0.3)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)
    print(f"Saved chart: {path}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Analyse NRB forex rates.")
    parser.add_argument("--csv", default=None, help="Path to a rates CSV in data/")
    args = parser.parse_args()

    df = load_latest_csv(args.csv)
    days = df["date"].nunique()
    print(f"Window: {df['date'].min().date()} to {df['date'].max().date()} "
          f"({days} days, {df['currency'].nunique()} currencies, {len(df)} rows)")

    usd = usd_spread(df)
    usd["sma_7d"] = usd["sell_per_unit_npr"].rolling(7).mean()

    summary = currency_summary(df)

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    summary_path = OUTPUT_DIR / "summary.csv"
    summary.to_csv(summary_path, index=False)
    print(f"Saved summary: {summary_path}")

    plot_usd_trend(usd, OUTPUT_DIR / "usd_npr_trend.png")
    plot_top_currencies(summary, OUTPUT_DIR / "top_currencies.png")

    print("\n=== USD/NPR buy-sell spread ===")
    print(f"Mean spread:   {usd['spread_npr'].mean():.2f} NPR "
          f"({usd['spread_pct'].mean():.3f}%)")
    print(f"Min spread:    {usd['spread_npr'].min():.2f} NPR on "
          f"{usd.loc[usd['spread_npr'].idxmin(), 'date'].date()}")
    print(f"Max spread:    {usd['spread_npr'].max():.2f} NPR on "
          f"{usd.loc[usd['spread_npr'].idxmax(), 'date'].date()}")

    usd_row = summary[summary["currency"] == "USD"].iloc[0]
    print("\n=== USD/NPR over the window ===")
    print(f"First sell:    {usd_row['first_sell_npr']:.2f} NPR")
    print(f"Latest sell:   {usd_row['latest_sell_npr']:.2f} NPR")
    print(f"Change:        {usd_row['change_npr']:+.2f} NPR "
          f"({usd_row['change_pct']:+.2f}%)")
    print(f"Volatility (std of daily % change): {usd_row['volatility_pct']:.3f}%")
    print(f"Latest 7-day SMA: {usd['sma_7d'].iloc[-1]:.2f} NPR")

    print("\n=== Top 5 currencies by sell rate (latest date) ===")
    print(summary[["currency", "name", "latest_sell_npr"]]
          .head(5).to_string(index=False))

    print("\n=== Biggest movers (largest single-day |% change|) ===")
    movers = summary.sort_values("max_daily_move_pct", ascending=False).head(5)
    print(movers[["currency", "max_daily_move_pct", "change_pct"]]
          .to_string(index=False))


if __name__ == "__main__":
    main()
