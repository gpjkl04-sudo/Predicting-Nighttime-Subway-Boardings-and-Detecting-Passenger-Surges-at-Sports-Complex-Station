"""Compare M0's first-half evaluations using the counts from report page 9."""

import argparse
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("m0_first_half_comparison.png"))
    args = parser.parse_args()

    periods = ["2025 H1\nModel selection", "2026 H1\nFollow-up"]
    caught = [22, 31]
    missed = [3, 13]
    false_alarms = [14, 9]
    recall = [hits / (hits + misses) for hits, misses in zip(caught, missed)]
    precision = [hits / (hits + false) for hits, false in zip(caught, false_alarms)]

    fig, (counts, rates) = plt.subplots(1, 2, figsize=(9, 4.5), layout="constrained")
    for values, bottom, label, color in [
        (caught, None, "Caught", "#087E82"),
        (missed, caught, "Missed", "#BD523D"),
    ]:
        bars = counts.bar(periods, values, bottom=bottom, label=label, color=color)
        counts.bar_label(bars, label_type="center", color="white")
    counts.set(title="Actual surge days", ylabel="Days", ylim=(0, 57))
    counts.legend()

    for series, offset, label, color in [
        (recall, -0.18, "Recall", "#087E82"),
        (precision, 0.18, "Precision", "#526B96"),
    ]:
        bars = rates.bar([offset, 1 + offset], series, width=0.34, label=label, color=color)
        rates.bar_label(bars, labels=[f"{value:.2%}" for value in series], padding=3)
    rates.set(xticks=[0, 1], xticklabels=periods, ylim=(0, 1.16), title="Alert performance")
    rates.yaxis.set_major_formatter(PercentFormatter(1))
    rates.legend()
    fig.suptitle("M0 caught more surge days in 2026 H1, but missed more too")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(args.output, dpi=180)
    plt.close(fig)


if __name__ == "__main__":
    main()
