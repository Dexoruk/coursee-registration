"""Draw the presentation comparison for the three deployments of the tuned image."""
import argparse
from bisect import bisect_right
import csv
import gzip
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import StrMethodFormatter

from summarize import summarize

TUNED_TRIALS = [
    ("tuned2", "Fixed 2"),
    ("tunedhpa", "Autoscaling 2–6"),
    ("tuned6", "6 ready at opening"),
]

SAME_ZONE_TRIALS = [
    ("zone2", "Fixed 2"),
    ("zonehpa", "Autoscaling 2–6"),
    ("zone6", "6 ready at opening"),
]


def draw(root, same_zone=False):
    trials = SAME_ZONE_TRIALS if same_zone else TUNED_TRIALS
    results = [summarize(root / mode) for mode, _ in trials]
    with (root / trials[1][0] / "replicas.csv").open() as file:
        samples = list(csv.DictReader(file))

    fig, (bars, pods) = plt.subplots(1, 2, figsize=(13.6, 7.65), width_ratios=[1.34, 1])
    fig.subplots_adjust(left=.145, right=.96, bottom=.20, top=.73, wspace=.28)
    fig.text(.055, .925, "Does starting with six pods help at registration opening?",
             fontsize=23, weight="bold", color="#19384a")
    context = "App, clients and PostgreSQL in us-central1-a" if same_zone else "Same tuned application and database"
    fig.text(.055, .864, f"{context}  ·  10,000 signed-in students  ·  45,000 planned choices",
             fontsize=14, color="#415763")
    measures = [
        ("Saw a successful add by 60 s", "#627e98", lambda r: r["students_observing_seat_by_60s"]),
        ("Saw a successful add by end", "#18796f", lambda r: r["students_observing_seat"]),
        ("Had a seat in PostgreSQL", "#263f53", lambda r: r["database"]["students_with_seat"]),
    ]
    if same_zone:
        measures = [
            ("Submitted a batch", "#627e98", lambda r: r["batches_sent"]),
            ("Saw a successful add by 60 s", "#18796f", lambda r: r["students_observing_seat_by_60s"]),
            ("Had a seat by the end", "#263f53", lambda r: r["database"]["students_with_seat"]),
        ]
    for i, (label, color, metric) in enumerate(measures):
        values = [metric(result) for result in results]
        series = bars.barh([j + (i-1)*.23 for j in range(len(trials))], values,
                           height=.19, label=label, color=color)
        bars.bar_label(series, labels=[f"{v:,}" for v in values], padding=4, fontsize=10)
    bars.set_title("From course selection to a confirmed seat" if same_zone else "Students who got at least one course", loc="left", weight="bold", pad=12)
    bars.set_yticks(range(len(trials)), [label for _, label in trials], fontsize=12)
    bars.invert_yaxis()
    bars.set_xlim(0, 11800)
    bars.set_xticks([0, 2500, 5000, 7500, 10000])
    bars.xaxis.set_major_formatter(StrMethodFormatter("{x:,.0f}"))
    bars.set_xlabel("Distinct students")
    bars.grid(axis="x", alpha=.2)
    fig.legend(*bars.get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(.049, .838),
               ncol=3, frameon=False, fontsize=11)
    times = [float(s["seconds_from_open"]) for s in samples]
    pods.axvspan(0, 60, color="#e1edf4", zorder=0)
    pods.axvline(60, color="#83969e", linestyle=":", linewidth=1)
    for field, label, color, style in [
        ("desired", "Requested", "#a94c29", "--"), ("ready", "Ready", "#18796f", "-")
    ]:
        pods.step(times, [int(s[field]) for s in samples], where="post", label=label,
                  color=color, linestyle=style, linewidth=2.4)
    pods.set_title("Pods during the autoscaling run", loc="left", weight="bold", pad=12)
    pods.set_xlim(0, max(times))
    pods.set_ylim(-.2, 6.8)
    pods.set_yticks(range(0, 7, 2))
    pods.set_xlabel("Seconds after opening")
    pods.legend(loc="lower right", frameon=False)
    pods.grid(axis="y", alpha=.2)
    for ax in (bars, pods):
        ax.set_axisbelow(True)
        for side in ("top", "right", "left"):
            ax.spines[side].set_visible(False)
    seats = [r["database"]["students_with_seat"] for r in results]
    def difference(value):
        return f"{abs(value):,} {'more' if value >= 0 else 'fewer'}"
    fig.text(.055, .092, f"With six ready, {difference(seats[2]-seats[1])} students got a seat than with autoscaling, "
             f"and {difference(seats[2]-seats[0])} than with fixed two.",
             fontsize=13, weight="bold", color="#19384a")
    fig.text(.055, .054, "One run per configuration. Shading marks the first 60 seconds, when students requested the registration page.",
             fontsize=11, color="#415763")
    basename = "zone-comparison" if same_zone else "tuning"
    for extension in ("png", "pdf"):
        fig.savefig(root / f"{basename}.{extension}", dpi=170)
    plt.close(fig)



def draw_opening(root):
    """Count requests still in flight and student-visible results from client timestamps."""
    fig, axes = plt.subplots(1, 2, figsize=(13, 6))
    fig.subplots_adjust(left=.08, right=.97, bottom=.21, top=.75, wspace=.25)
    fig.text(.06, .93, "What happened during the registration rush?", fontsize=22,
             weight="bold", color="#19384a")
    fig.text(.06, .865, "GCP · us-central1-a · 10,000 signed-in students in each run",
             fontsize=13, color="#415763")
    for (mode, label), color in zip(SAME_ZONE_TRIALS, ["#516688", "#ba591f", "#18796f"]):
        with gzip.open(root / mode / "students.jsonl.gz", "rt") as file:
            rows = [json.loads(line) for line in file]
        starts = sorted(row["page_at"] for row in rows)
        ends = sorted(row["page_at"] + row["page_ms"] for row in rows)
        adds = sorted(row["completed_at"] for row in rows if "ADDED" in row.get("outcomes", []))
        last = (max(ends[-1], adds[-1]) + 999) // 1000
        seconds = range(last + 1)
        pending = [bisect_right(starts, t*1000) - bisect_right(ends, t*1000) for t in seconds]
        got_seat = [bisect_right(adds, t*1000) for t in seconds]
        axes[0].plot(seconds, pending, color=color, label=label, lw=2.3)
        axes[1].plot(seconds, got_seat, color=color, lw=2.3)
    axes[0].set_title("Students waiting for the registration page", loc="left", weight="bold")
    axes[1].set_title("Students who saw their first successful add", loc="left", weight="bold")
    axes[1].set_ylim(0, 10500)
    for ax in axes:
        ax.axvspan(0, 60, color="#e1edf4", alpha=.65, zorder=0)
        ax.set_xlim(left=0)
        ax.set_ylim(bottom=0)
        ax.set_xlabel("Seconds after opening")
        ax.yaxis.set_major_formatter(StrMethodFormatter("{x:,.0f}"))
        ax.grid(axis="y", alpha=.2)
        ax.spines[["top","right"]].set_visible(False)
    fig.legend(*axes[0].get_legend_handles_labels(), loc="upper left",
               bbox_to_anchor=(.05,.852), ncol=3, frameon=False)
    fig.text(.06,.07,"Shading marks the 60-second arrival window. A page request stops counting as waiting when it returns or times out.",
             fontsize=10.5, color="#415763")
    for ext in ("png", "pdf"):
        fig.savefig(root / f"zone-timeline.{ext}", dpi=170)
    plt.close(fig)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("results", type=Path)
    parser.add_argument("--same-zone", action="store_true")
    args = parser.parse_args()
    draw(args.results, args.same_zone)
    if args.same_zone:
        draw_opening(args.results)
