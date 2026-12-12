"""Plot the increase in MAE after shuffling all schedule features together."""

import argparse
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", type=Path, help="schedule_importance_2025.csv from reproduce.py")
    parser.add_argument("--output", type=Path, default=Path("schedule_importance_2025.png"))
    args = parser.parse_args()

    results = pd.read_csv(args.csv).sort_values("repeat")
    increase = results["mae_increase"]
    if increase.empty or not increase.notna().all():
        parser.error("The CSV must contain at least one complete permutation result.")

    fig, ax = plt.subplots(figsize=(8, 4), layout="constrained")
    ax.bar(results["repeat"], increase, color="#087E82")
    ax.axhline(increase.mean(), color="#364152", linestyle="--",
               label=f"Mean MAE increase: {increase.mean():,.0f}")
    ax.set(title="2025 | All KBO schedule features shuffled together",
           xlabel="Shuffle repetition", ylabel="MAE change (passengers per night)")
    ax.legend()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(args.output, dpi=180)
    plt.close(fig)


if __name__ == "__main__":
    main()
