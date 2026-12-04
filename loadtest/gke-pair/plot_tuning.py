"""Regenerate the presentation figure from database audits and per-student traces."""
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import StrMethodFormatter

from summarize import summarize

trials = [
    ("fixed", "2 fixed"),
    ("hpa", "HPA 2–6"),
    ("warm6", "6 pre-warmed"),
    ("grace6", "6 + probe tolerance"),
    ("tuned6", "6 + probe and app fixes"),
]


def draw(root):
    results = [(label, summarize(root / mode)) for mode, label in trials]
    fig, ax = plt.subplots(figsize=(12.8, 7.2))
    fig.subplots_adjust(left=.24, right=.90, bottom=.17, top=.77)
    fig.suptitle("How many students got at least one course?", x=.06, y=.95,
                 ha="left", fontsize=24, weight="bold", color="#1b3545")
    fig.text(.06, .87, "10,000 pre-authenticated students  ·  45,000 choices  ·  arrivals over 60 seconds",
             fontsize=13, color="#374f5f")
    series = [
        ("Student saw success by 60 s", "#7196b0", lambda r: r["students_observing_seat_by_60s"]),
        ("Student saw success by end", "#147b72", lambda r: r["students_observing_seat"]),
        ("Seat confirmed in database", "#253f55", lambda r: r["database"]["students_with_seat"]),
    ]
    for i, (label, color, metric) in enumerate(series):
        values = [metric(result) for _, result in results]
        bars = ax.barh([j + (i - 1) * .23 for j in range(len(results))], values,
                       height=.20, label=label, color=color)
        ax.bar_label(bars, labels=[f"{v:,}" for v in values], padding=4, fontsize=10)
    ax.set_yticks(range(len(results)), [label for label, _ in results], fontsize=12)
    ax.invert_yaxis()
    ax.set_xlim(0, 10900)
    ax.xaxis.set_major_formatter(StrMethodFormatter("{x:,.0f}"))
    ax.set_xlabel("Distinct students")
    ax.grid(axis="x", alpha=.2)
    ax.set_axisbelow(True)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    fig.legend(*ax.get_legend_handles_labels(), loc="upper left",
               bbox_to_anchor=(.055, .854), ncol=3, frameon=False)
    fig.text(.06, .045, "Each configuration ran once. A client can time out before receiving a committed result.",
             fontsize=11, color="#374f5f")
    for extension in ("png", "pdf"):
        fig.savefig(root / f"tuning.{extension}", dpi=170)
    plt.close(fig)


if __name__ == "__main__":
    draw(Path(sys.argv[1]))
