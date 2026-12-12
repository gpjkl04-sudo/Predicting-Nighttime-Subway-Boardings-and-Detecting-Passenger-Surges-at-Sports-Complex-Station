"""Evaluate frozen M0 predictions. Uses only the Python standard library."""
import csv
from datetime import date, timedelta
from math import isfinite
from pathlib import Path
from statistics import mean

ROOT = Path(__file__).resolve().parent
PERIODS = [
    ("2025", date(2025, 1, 1), date(2025, 12, 31)),
    ("2025-H1", date(2025, 1, 1), date(2025, 6, 30)),
    ("2026-H1", date(2026, 1, 1), date(2026, 6, 30)),
]


def load_predictions():
    records = {}
    with (ROOT / "research_check/daily.csv").open(encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            day = date.fromisoformat(row["date"])
            values = tuple(float(row[k]) for k in ("actual", "M0", "threshold"))
            if day in records or not all(map(isfinite, values)) or values[2] <= 0:
                raise ValueError(f"Invalid or duplicate row on {day}")
            records[day] = values
    if len(records) != 546:
        raise ValueError("Expected exactly 546 daily predictions")
    return records


def evaluate(rows, multiplier):
    # Use unrounded predictions. Only the alarm depends on the multiplier.
    tp = fp = fn = 0
    errors = []
    for actual, prediction, threshold in rows:
        surge = actual > threshold
        alarm = prediction > multiplier * threshold
        tp += surge and alarm
        fp += alarm and not surge
        fn += surge and not alarm
        errors.append(actual - prediction)
    return dict(
        multiplier=multiplier, days=len(rows), TP=tp, FP=fp, FN=fn,
        recall=tp / (tp + fn) if tp + fn else None,
        precision=tp / (tp + fp) if tp + fp else None,
        F1=2 * tp / (2 * tp + fp + fn) if 2 * tp + fp + fn else None,
        MAE=mean(map(abs, errors)),
        coverage=mean(e <= 0 for e in errors),
        pinball_75=mean(max(.75 * e, -.25 * e) for e in errors),
    )


def main():
    records = load_predictions()
    results = []
    for label, start, end in PERIODS:
        rows = [records[start + timedelta(days=i)] for i in range((end - start).days + 1)]
        for multiplier in (1.0, .95, .90):
            results.append(dict(period=label, **evaluate(rows, multiplier)))
    with (ROOT / "research_check/m0_diagnostics.csv").open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(results[0]), lineterminator="\n")
        writer.writeheader()
        for result in results:
            writer.writerow({k: round(v, 8) if isinstance(v, float) else v for k, v in result.items()})


if __name__ == "__main__":
    main()
