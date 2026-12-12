"""Plot schedule permutation importance from the M0 report or a results CSV.

With no CSV, show the published M0 mean from KBO_G3_Final_M0(1).pdf, page 8.
For the 30 M0 repetitions, pass permutation_M0.csv from feature/g3-data with --m0.
A CSV without --m0 retains the original schedule permutation plot.
"""

import argparse
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", type=Path, nargs="?", help="permutation_M0.csv with --m0, or a repeat/mae_increase CSV")
    parser.add_argument("--m0", action="store_true", help="Validate and plot the 30 M0 repetitions")
    parser.add_argument("--output", type=Path, default=Path("schedule_importance_2025.png"))
    args = parser.parse_args()

    fig, ax = plt.subplots(figsize=(8, 4), layout="constrained")
    if args.csv is None:
        bars = ax.bar(["Published mean across 30 repetitions"], [1964], color="#087E82")
        ax.bar_label(bars, labels=["+1,964"], padding=4)
        ax.set_ylim(0, 2250)
        ax.set_title("M0 | 2025 within-month schedule shuffle")
    else:
        try:
            results = pd.read_csv(args.csv)
            if args.m0 and {"year", "group", "iteration", "MAE_delta"}.issubset(results.columns):
                selected = results.loc[
                    (results["year"] == 2025) & (results["group"] == "KBO"),
                    ["iteration", "MAE_delta"],
                ]
                results = selected.rename(columns={"iteration": "repeat", "MAE_delta": "mae_increase"})
                results["repeat"] = pd.to_numeric(results["repeat"]) + 1
            results = results.sort_values("repeat")
            increase = pd.to_numeric(results["mae_increase"])
        except (OSError, KeyError, ValueError) as exc:
            parser.error(str(exc))
        if increase.empty or not np.isfinite(increase).all():
            parser.error("Provide at least one finite MAE change.")
        if args.m0 and (
            results["repeat"].tolist() != list(range(1, 31)) or round(increase.mean()) != 1964
        ):
            parser.error("M0 requires repetitions 1–30 and a rounded mean of 1,964.")
        ax.bar(results["repeat"], increase, color="#087E82")
        ax.axhline(increase.mean(), color="#364152", linestyle="--",
                   label=f"Mean MAE increase: {increase.mean():,.3f}")
        title = "M0 | 2025 within-month schedule shuffle" if args.m0 else "2025 | Schedule shuffle"
        ax.set(title=title, xlabel="Shuffle repetition")
        ax.legend()
    ax.set_ylabel("MAE change (passengers per night)")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(args.output, dpi=180)
    plt.close(fig)


if __name__ == "__main__":
    main()
