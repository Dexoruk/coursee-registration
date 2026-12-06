"""Draw the opening comparison from the three measured GKE runs."""
import argparse
import csv
import gzip
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import StrMethodFormatter


TRIALS = [
    ("fixed", "Fixed 2", "#236191", "--"),
    ("hpa", "HPA 2–6", "#bd5421", "-"),
    ("warm6", "6 ready before opening", "#087864", "-"),
]
STAGES = [
    ("first_minute_pages", "Page requested\nby 60 s"),
    ("first_minute_batches_sent", "Quick Add sent\nby 60 s"),
    ("first_minute_batches_observed", "Batch result\nby 60 s"),
    ("batches_observed", "Batch result\nby end of run"),
]


def csv_rows(path):
    with path.open() as file:
        return list(csv.DictReader(file))


def draw(root):
    data = json.loads((root / "summary.json").read_text())
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 12,
                         "axes.spines.top": False, "axes.spines.right": False})
    fig = plt.figure(figsize=(14.4, 8.1), facecolor="white")
    fig.text(.065, .925, "10,000 students at registration opening",
             fontsize=29, weight="bold", color="#243845")
    fig.text(.065, .872, "Same course choices, opening window and database in all three GKE trials",
             fontsize=16, color="#435962")
    grid = fig.add_gridspec(2, 2, left=.14, right=.97, top=.72, bottom=.16,
                            width_ratios=[1.02, 1], height_ratios=[1.2, .72], wspace=.27, hspace=.45)
    bars = fig.add_subplot(grid[:, 0])
    responses = fig.add_subplot(grid[0, 1])
    pods = fig.add_subplot(grid[1, 1], sharex=responses)
    xmax = 60
    legend = []
    for trial_index, (mode, label, color, style) in enumerate(TRIALS):
        result = data[mode]
        for i, (field, _) in enumerate(STAGES):
            y = i + (trial_index - 1) * .235
            value = result[field]
            handle = bars.barh(y, value, height=.19, color=color)
            bars.text(value + 105, y, f"{value:,}", va="center", fontsize=10, weight="bold", color=color)
        legend.append(handle[0])
        with gzip.open(root / mode / "students.jsonl.gz", "rt") as trace:
            students = [json.loads(line) for line in trace]
        completed = sorted(s["completed_at"] / 1000 for s in students if "completed_at" in s)
        responses.step([0, *completed], range(len(completed) + 1), where="post", color=color, lw=2.3)
        samples = csv_rows(root / mode / "replicas.csv")
        seconds = [float(s["seconds_from_open"]) for s in samples]
        pods.step(seconds, [int(s["ready"]) for s in samples], where="post",
                  color=color, lw=2.2, ls=style)
        if mode == "hpa":
            pods.step(seconds, [int(s["desired"]) for s in samples], where="post",
                      color=color, lw=1.5, ls=":")
        xmax = max(xmax, seconds[-1], max(completed, default=0))

    hpa = csv_rows(root / "hpa/pod-observation.csv")
    tick = int(hpa[0]["observed_epoch"]) - int((root / "hpa/epoch.txt").read_text())
    pods.scatter(tick, sum(s["ready_at_observation"] == "True" for s in hpa),
                 color=TRIALS[1][2], s=28, zorder=4)
    for ax in (responses, pods):
        ax.axvspan(0, 60, color="#e9f0f4", zorder=-2)
        ax.axvline(60, color="#81939d", ls=":", lw=1.1)
        ax.grid(axis="y", color="#dce2e5", lw=.6)
        ax.set_xlim(0, max(xmax, tick) + 2)
    for ax in (bars, responses, pods):
        ax.set_axisbelow(True)
        ax.spines["left"].set_visible(False)
        ax.spines["bottom"].set_color("#a9b5bb")
        ax.tick_params(axis="y", length=0)

    bars.set_title("Students reaching each step", loc="left", weight="bold")
    bars.set_yticks(range(len(STAGES)), [name for _, name in STAGES])
    bars.invert_yaxis()
    bars.set_xlim(0, 11900)
    bars.set_xticks([0, 5000, 10000], ["0", "5k", "10k"])
    bars.grid(axis="x", color="#dce2e5", lw=.6)
    responses.set_title("Completed batch responses", loc="left", weight="bold")
    responses.yaxis.set_major_formatter(StrMethodFormatter("{x:,.0f}"))
    responses.tick_params(labelbottom=False)
    pods.set_title("Ready pods and HPA target (dotted)", loc="left", weight="bold")
    pods.set_ylim(-.3, 6.8)
    pods.set_yticks([0, 2, 4, 6])
    pods.set_xlabel("Seconds after opening")
    fig.legend(legend, [t[1] for t in TRIALS], loc="upper left", bbox_to_anchor=(.055, .84),
               ncol=3, frameon=False, columnspacing=2.5)
    seats = [data[t[0]]["database"]["students_with_seat"] for t in TRIALS]
    fig.text(.065, .062, f"Students who secured a seat in PostgreSQL:  {seats[0]:,} (fixed 2)     "
             f"{seats[1]:,} (HPA)     {seats[2]:,} (6 ready before opening)", fontsize=13)
    for ext in ("pdf", "png"):
        fig.savefig(root / f"comparison.{ext}", dpi=170)
    plt.close(fig)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("results", type=Path)
    draw(parser.parse_args().results)
