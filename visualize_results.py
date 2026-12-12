"""Plot the 2025 matched A1/B1 comparison from KBO_Final.pdf, page 6.

Usage: python visualize_results.py --output kbo_schedule_mae.png
Requires matplotlib. The inputs are the published, rounded MAE values.
"""

import argparse
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("kbo_schedule_mae.png"))
    args = parser.parse_args()

    calendar_mae = 2454
    schedule_mae = 1661
    reduction = calendar_mae - schedule_mae
    reduction_percent = 100 * reduction / calendar_mae

    fig, ax = plt.subplots(figsize=(8, 3.6), layout="constrained")
    bars = ax.barh(
        ["A1 | Calendar only", "B1 | Calendar + KBO schedule"],
        [calendar_mae, schedule_mae],
        color=["#68788C", "#087E82"],
    )
    ax.invert_yaxis()
    ax.bar_label(bars, labels=[f"{calendar_mae:,}", f"{schedule_mae:,}"], padding=6)
    ax.set_xlim(0, 2850)
    ax.set_xlabel("Mean absolute error (passengers per night)")
    ax.set_title(
        f"KBO schedule features reduced MAE by {reduction_percent:.1f}%\n"
        f"2025 comparison | Same HGB settings | {reduction:,} fewer passengers of MAE",
        loc="left",
    )
    ax.spines[["top", "right", "left"]].set_visible(False)
    ax.set_axisbelow(True)
    ax.grid(axis="x", alpha=0.18)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(args.output, dpi=180)
    plt.close(fig)


if __name__ == "__main__":
    main()
