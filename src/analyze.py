#!/usr/bin/env python3
"""Analyse Nepal Rastra Bank (NRB) forex rates saved by ``fetch_rates.py``.

What it computes, from the tidy CSV in ``data/``:
  1. USD/NPR daily buy-sell spread (NPR and % of the buy rate)
  2. Currencies ranked by sell rate on the latest date
  3. 7-day simple moving average (SMA) of the USD/NPR sell rate
  4. Volatility: standard deviation of daily % changes in the sell rate,
     for every currency, plus the biggest single-day movers
  5. Change in the sell rate over the window, for every currency

Outputs (in the project ``output/`` folder):
  * ``summary.csv``  -- one row per currency: latest rates, change over the
    window, average spread, volatility
  * ``usd_npr_trend.png`` -- USD/NPR sell rate with its 7-day moving average
  * ``top_currencies.png`` -- bar chart of the 10 highest sell rates
    (per 1 unit) on the latest date
  * ``window_change.png`` -- bar chart of every currency's % change over
    the window, so gainers and losers are visible at a glance
  * a printed summary table

Rounding rule: rates are shown to 4 decimals when below NPR 10 (INR,
KRW, JPY, THB) and to 2 decimals otherwise, so small-currency values are
never rounded away to zero. All statistics are computed from the full
precision CSV values, not from the rounded display values.

Usage:
    python src/analyze.py                                   # latest CSV in data/
    python src/analyze.py --csv data/nrb_forex_rates_....csv
"""

import argparse
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # must be set before pyplot is imported
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"
OUTPUT_DIR = PROJECT_ROOT / "output"

REQUIRED_COLUMNS = {
    "date", "currency", "currency_name", "unit",
    "buy_per_unit_npr", "sell_per_unit_npr",
}


def round_rate(value: float) -> float:
    """Round a per-unit rate for display: 4 dp below NPR 10, else 2 dp.

    Fixed 2 dp rounding used to show INR as 1.60 instead of 1.6015 and
    KRW's window change as 0.00 NPR instead of +0.0006 NPR.
    """
    return round(value, 4) if abs(value) < 10 else round(value, 2)


def load_latest_csv(explicit: str | None) -> pd.DataFrame:
    if explicit:
        path = Path(explicit)
        if not path.exists():
            raise SystemExit(f"Error: CSV not found: {path}")
    else:
        csvs = sorted(DATA_DIR.glob("nrb_forex_rates_*.csv"))
        if not csvs:
            raise SystemExit(
                "No rates CSV found in data/. Run: python src/fetch_rates.py"
            )
        # Pick by the window END date in the filename, not plain name
        # order: sorting names compares the start date first, so a
        # narrow recent window would beat a wider window ending later.
        def _end_date(p):
            parts = p.stem.rsplit("_to_", 1)
            return parts[1] if len(parts) == 2 else ""
        path = max(csvs, key=lambda p: (_end_date(p), p.name))
    print(f"Loading {path}")
    df = pd.read_csv(path, parse_dates=["date"])
    validate_frame(df, path)
    return df.sort_values(["currency", "date"]).reset_index(drop=True)


def validate_frame(df: pd.DataFrame, path: Path) -> None:
    """Check the CSV is usable and warn about gaps, before analysing."""
    if df.empty:
        raise SystemExit(f"Error: {path} has no data rows.")
    missing = REQUIRED_COLUMNS - set(df.columns)
    if missing:
        raise SystemExit(
            f"Error: {path} is missing columns: {sorted(missing)}. "
            "It may not be a rates CSV from src/fetch_rates.py."
        )
    if df[["buy_per_unit_npr", "sell_per_unit_npr"]].isna().any().any():
        raise SystemExit(f"Error: {path} contains missing buy/sell values.")
    if df["date"].isna().any():
        raise SystemExit(f"Error: {path} contains unparseable dates.")
    numeric = df[["buy_per_unit_npr", "sell_per_unit_npr"]].apply(
        pd.to_numeric, errors="coerce")
    if numeric.isna().any().any() or not np.isfinite(numeric).all().all():
        raise SystemExit(f"Error: {path} contains non-numeric or infinite rates.")
    if (df["buy_per_unit_npr"] <= 0).any():
        # A zero buy rate makes the spread percentage infinite.
        raise SystemExit(f"Error: {path} contains non-positive buy rates.")
    if (df["sell_per_unit_npr"] <= 0).any():
        raise SystemExit(f"Error: {path} contains non-positive sell rates.")
    if df.duplicated(subset=["date", "currency"]).any():
        raise SystemExit(
            f"Error: {path} contains duplicate rows for a currency and "
            "date, which would corrupt daily change and volatility.")
    if (df["sell_per_unit_npr"] < df["buy_per_unit_npr"]).any():
        print(
            "Warning: some rows have a sell rate below the buy rate.",
            file=sys.stderr,
        )
    dates = sorted(df["date"].dt.date.unique())
    expected_days = (dates[-1] - dates[0]).days + 1
    if len(dates) < expected_days:
        print(
            f"Note: {len(dates)} publication days in a {expected_days}-day "
            "window. NRB publishes on business days only.",
            file=sys.stderr,
        )
    per_currency = df.groupby("currency")["date"].nunique()
    short = per_currency[per_currency < len(dates)]
    if not short.empty:
        print(
            "Warning: currencies with fewer days than the window: "
            + ", ".join(f"{c} ({n})" for c, n in short.items()),
            file=sys.stderr,
        )


def usd_spread(df: pd.DataFrame) -> pd.DataFrame:
    """Daily USD/NPR buy-sell spread, in NPR and as % of the buy rate."""
    usd = df[df["currency"] == "USD"].copy()
    if usd.empty:
        raise SystemExit("Error: no USD rows in the data; cannot analyse USD.")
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
                "name": group["currency_name"].iloc[-1],
                "latest_date": group["date"].iloc[-1].date().isoformat(),
                "latest_buy_npr": round_rate(group["buy_per_unit_npr"].iloc[-1]),
                "latest_sell_npr": round_rate(last),
                "first_sell_npr": round_rate(first),
                "change_npr": round_rate(last - first),
                "change_pct": round((last - first) / first * 100, 2),
                "avg_spread_npr": round(
                    (group["sell_per_unit_npr"] - group["buy_per_unit_npr"]).mean(), 4
                ),
                # A currency seen on a single day has no daily moves;
                # report 0.0 instead of leaking NaN into summary.csv.
                "volatility_pct": round(
                    daily_change_pct.std() if daily_change_pct.notna().sum() > 1
                    else 0.0, 3),
                "max_daily_move_pct": round(
                    daily_change_pct.abs().max()
                    if daily_change_pct.notna().any() else 0.0, 2),
            }
        )
    summary = pd.DataFrame(rows)
    return summary.sort_values("latest_sell_npr", ascending=False).reset_index(drop=True)


def _source_note(df: pd.DataFrame) -> str:
    start = df["date"].min().date()
    end = df["date"].max().date()
    return f"Source: Nepal Rastra Bank, {start} to {end}"


def plot_usd_trend(usd: pd.DataFrame, path: Path, source_note: str) -> None:
    usd = usd.copy()
    usd["sma_7d"] = usd["sell_per_unit_npr"].rolling(7).mean()
    fig, ax = plt.subplots(figsize=(10, 5))
    ax.plot(usd["date"], usd["sell_per_unit_npr"], marker="o", linewidth=2,
            label="USD/NPR sell rate")
    ax.plot(usd["date"], usd["sma_7d"], linewidth=2, linestyle="--",
            label="7-day moving average")
    ax.set_title("USD/NPR Sell Rate - Nepal Rastra Bank")
    ax.set_xlabel("Date")
    ax.set_ylabel("NPR per 1 USD")
    ax.legend()
    ax.grid(alpha=0.3)
    fig.text(0.01, 0.01, source_note, fontsize=8, color="gray")
    fig.autofmt_xdate(rotation=30)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)
    print(f"Saved chart: {path}")


def plot_top_currencies(summary: pd.DataFrame, path: Path,
                        latest_date: str, source_note: str) -> None:
    top = summary.head(10).iloc[::-1]  # ascending, so largest bar is on top
    fig, ax = plt.subplots(figsize=(10, 5))
    ax.barh(top["currency"], top["latest_sell_npr"])
    for i, value in enumerate(top["latest_sell_npr"]):
        ax.text(value + 3, i, f"{value:,.2f}", va="center")
    ax.set_title(f"Highest NPR Sell Rates per 1 Unit - {latest_date}")
    ax.set_xlabel("NPR per 1 unit of currency")
    ax.grid(axis="x", alpha=0.3)
    fig.text(0.01, 0.01, source_note, fontsize=8, color="gray")
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)
    print(f"Saved chart: {path}")


def plot_window_change(summary: pd.DataFrame, path: Path,
                       source_note: str) -> None:
    """Bar chart of every currency's % change over the window.

    Gainers in green, losers in red, so the one currency that gained
    (KRW in the 10 Nov - 10 Dec 2026 window) is not hidden in a table.
    """
    ordered = summary.sort_values("change_pct")
    colors = ["green" if v >= 0 else "crimson" for v in ordered["change_pct"]]
    lo = ordered["change_pct"].min()
    hi = ordered["change_pct"].max()
    fig, ax = plt.subplots(figsize=(10, 6))
    ax.barh(ordered["currency"], ordered["change_pct"], color=colors)
    # Pad both ends so the +/- labels never clip at the axis edge.
    ax.set_xlim(lo - 1.0, max(hi + 1.0, 1.0))
    for i, value in enumerate(ordered["change_pct"]):
        ax.text(value + (0.15 if value >= 0 else -0.15), i,
                f"{value:+.2f}%", va="center",
                ha="left" if value >= 0 else "right")
    ax.axvline(0, color="black", linewidth=0.8)
    ax.set_title("Change in Sell Rate over the Window (%)")
    ax.set_xlabel("Change in NPR sell rate (%)")
    ax.grid(axis="x", alpha=0.3)
    fig.text(0.01, 0.01, source_note, fontsize=8, color="gray")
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
    latest_date = df["date"].max().date().isoformat()
    print(f"Window: {df['date'].min().date()} to {latest_date} "
          f"({days} days, {df['currency'].nunique()} currencies, {len(df)} rows)")

    usd = usd_spread(df)
    usd["sma_7d"] = usd["sell_per_unit_npr"].rolling(7).mean()

    summary = currency_summary(df)
    source_note = _source_note(df)

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    summary_path = OUTPUT_DIR / "summary.csv"
    summary.to_csv(summary_path, index=False)
    print(f"Saved summary: {summary_path}")

    plot_usd_trend(usd, OUTPUT_DIR / "usd_npr_trend.png", source_note)
    plot_top_currencies(summary, OUTPUT_DIR / "top_currencies.png",
                        latest_date, source_note)
    plot_window_change(summary, OUTPUT_DIR / "window_change.png", source_note)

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

    gainers = summary[summary["change_pct"] > 0]["currency"].tolist()
    print("\n=== Currencies that gained against the NPR ===")
    print(", ".join(gainers) if gainers else "None")


if __name__ == "__main__":
    main()
