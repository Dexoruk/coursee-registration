"""Draw the presentation comparison for the three deployments of the tuned image."""
import csv
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import StrMethodFormatter

from summarize import summarize

TRIALS = [
    ("tuned2", "Fixed 2"),
    ("tunedhpa", "Autoscaling 2–6"),
    ("tuned6", "6 ready at opening"),
]


def draw(root):
    results = [summarize(root / mode) for mode, _ in TRIALS]
    with (root / "tunedhpa/replicas.csv").open() as file:
        samples = list(csv.DictReader(file))

    fig, (bars, pods) = plt.subplots(1, 2, figsize=(13.6, 7.65), width_ratios=[1.34, 1])
    fig.subplots_adjust(left=.145, right=.96, bottom=.20, top=.73, wspace=.28)
    fig.text(.055, .925, "Does starting with six pods help at registration opening?",
             fontsize=23, weight="bold", color="#19384a")
    fig.text(.055, .864, "Same tuned application and database  ·  10,000 signed-in students  ·  45,000 planned choices",
             fontsize=14, color="#415763")
    measures = [
        ("Saw a successful add by 60 s", "#627e98", lambda r: r["students_observing_seat_by_60s"]),
        ("Saw a successful add by end", "#18796f", lambda r: r["students_observing_seat"]),
        ("Had a seat in PostgreSQL", "#263f53", lambda r: r["database"]["students_with_seat"]),
    ]
    for i, (label, color, metric) in enumerate(measures):
        values = [metric(result) for result in results]
        series = bars.barh([j + (i-1)*.23 for j in range(len(TRIALS))], values,
                           height=.19, label=label, color=color)
        bars.bar_label(series, labels=[f"{v:,}" for v in values], padding=4, fontsize=10)
    bars.set_title("Students who got at least one course", loc="left", weight="bold", pad=12)
    bars.set_yticks(range(len(TRIALS)), [label for _, label in TRIALS], fontsize=12)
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
    for extension in ("png", "pdf"):
        fig.savefig(root / f"tuning.{extension}", dpi=170)
    plt.close(fig)


if __name__ == "__main__":
    draw(Path(sys.argv[1]))
