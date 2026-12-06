"""Plot the observed traffic and Quick Add decisions for a completed Locust run."""

import argparse
import csv
from collections import Counter
from pathlib import Path
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt


def main():
    p = argparse.ArgumentParser()
    p.add_argument("stats", type=Path)
    p.add_argument("output", type=Path)
    p.add_argument("--title", default="Registration opening")
    args = p.parse_args()
    counters = {key: Counter() for key in ("page_sent", "add_sent", "add_completed")}
    for f in args.stats.parent.glob("arrivals-*.csv"):
        with f.open() as stream:
            for row in csv.DictReader(stream):
                counters[row["stage"]][int(row["second"])] += int(row["count"])
    with args.stats.open() as stream:
        rows = list(csv.DictReader(stream))
    outcomes = {
        row["Name"]: int(row["Request Count"])
        for row in rows
        if row["Type"] == "Choice"
    }
    if not outcomes or not counters["page_sent"]:
        p.error(
            "The stats and per-worker arrival CSVs from one completed run are required."
        )
    fig, axes = plt.subplots(
        1, 2, figsize=(11.8, 4.4), gridspec_kw={"width_ratios": [1.8, 1]}
    )
    labels = {
        "page_sent": "Preparation page requested",
        "add_sent": "Quick Add sent",
        "add_completed": "Batch result received",
    }
    for key, counts in counters.items():
        if counts:
            x = range(min(counts), max(counts) + 1)
            axes[0].plot(x, [counts[t] for t in x], label=labels[key], linewidth=1.7)
    axes[0].set(
        xlabel="Seconds after registration opened", ylabel="Students per second"
    )
    axes[0].legend(frameon=False)
    axes[0].grid(axis="y", alpha=0.2)
    order = sorted(outcomes, key=outcomes.get)
    bars = axes[1].barh(order, [outcomes[k] for k in order], color="#315e81")
    axes[1].bar_label(bars, fmt="%d", padding=3)
    axes[1].set_xlabel("Observed course decisions")
    axes[1].set_xlim(0, max(outcomes.values()) * 1.22)
    fig.suptitle(args.title)
    fig.tight_layout()
    fig.savefig(args.output, dpi=160)
    plt.close(fig)


if __name__ == "__main__":
    main()
