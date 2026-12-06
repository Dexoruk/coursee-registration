"""Chart the distributed-Locust openings from Locust's own statistics.

    python loadtest/gke-pair/plot_locust.py experiments/gcp-10k-locust-2026-12-06

Reads round-*/<mode>/locust_stats.csv, locust_stats_history.csv, epoch.txt and database.json.
Writes locust-summary.csv and locust-opening.pdf/.png into that folder.
"""
import csv
import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

LABELS = {"c8": "Fixed 2 pods", "fh": "Autoscaling 2-6", "f6": "6 ready pods"}
COLORS = {"c8": "#0f766e", "fh": "#c2410c", "f6": "#1d4ed8"}
PAGE, ADD = "Opening / preparation", "Opening / Quick Add"


def num(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def summary(d):
    stats = {(r["Type"], r["Name"]): r for r in csv.DictReader((d / "locust_stats.csv").open())}
    page = next(r for (t, n), r in stats.items() if n == PAGE)
    add = next(r for (t, n), r in stats.items() if n == ADD)
    choice = {n: int(r["Request Count"]) for (t, n), r in stats.items() if t == "Choice"}
    db = json.loads((d / "database.json").read_text())
    return {
        "mode": d.name, "round": d.parent.name,
        "page_requests": int(page["Request Count"]), "page_failures": int(page["Failure Count"]),
        "page_median_ms": num(page["Median Response Time"]), "page_p95_ms": num(page["95%"]),
        "add_requests": int(add["Request Count"]), "add_failures": int(add["Failure Count"]),
        "add_median_ms": num(add["Median Response Time"]), "add_p95_ms": num(add["95%"]),
        "choices_added": choice.get("ADDED", 0), "choices_full": choice.get("SECTION_FULL", 0),
        "choices_consent": choice.get("CONSENT_REQUIRED", 0),
        "students_with_seat": db["students_with_seat"], "confirmed_registrations": db["confirmed"],
    }


def history(d, name, window=9):
    """Requests and failures per second, from the change in Locust's running totals over 9 rows
    (workers report every 3 seconds). Locust's own Requests/s column keeps its last value once
    requests stop."""
    epoch = float((d / "epoch.txt").read_text())
    rows = [r for r in csv.DictReader((d / "locust_stats_history.csv").open()) if r["Name"] == name]
    points = [(float(r["Timestamp"]) - epoch, num(r["Total Request Count"]) or 0, num(r["Total Failure Count"]) or 0)
              for r in rows]
    out = []
    for i in range(window, len(points)):
        t0, n0, f0 = points[i - window]
        t1, n1, f1 = points[i]
        if t1 > t0:
            out.append((t1, (n1 - n0) / (t1 - t0), (f1 - f0) / (t1 - t0)))
    return out


def main(root):
    root = Path(root)
    runs = [d for d in sorted(root.glob("round-*/*")) if (d / "locust_stats.csv").exists()
            and (d / "database.json").exists()]
    rows = [summary(d) for d in runs]
    with (root / "locust-summary.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, list(rows[0]))
        w.writeheader()
        w.writerows(rows)

    plt.rcParams.update({"font.size": 12, "axes.spines.top": False, "axes.spines.right": False})
    fig, axes = plt.subplots(1, 3, figsize=(15, 4.8), gridspec_kw={"width_ratios": [1.2, 1.2, 1]})
    for d in runs:
        mode = d.name
        for ax, name in ((axes[0], PAGE), (axes[1], ADD)):
            pts = [(t, ok, bad) for t, ok, bad in history(d, name) if -10 <= t <= 200]
            if pts:
                t, ok, bad = zip(*pts)
                ax.plot(t, ok, color=COLORS[mode], lw=1.8, label=LABELS[mode])
                ax.plot(t, bad, color=COLORS[mode], lw=1.2, ls=":")
    for ax, title in ((axes[0], "Preparation page requests per second"),
                      (axes[1], "Quick Add requests per second")):
        ax.axvspan(0, 60, color="#fde68a", alpha=0.35, lw=0, zorder=0)
        ax.set_xlabel("Seconds after registration opened")
        ax.set_title(title, loc="left", fontsize=12.5)
        ax.set_xlim(-10, 200)
    axes[0].legend(frameon=False, fontsize=10, title="solid: all, dotted: failed", title_fontsize=9.5)
    x = range(len(rows))
    axes[2].bar(x, [r["students_with_seat"] for r in rows], color=[COLORS[r["mode"]] for r in rows], width=0.6)
    for i, r in enumerate(rows):
        axes[2].text(i, r["students_with_seat"] + 150, f"{r['students_with_seat']:,}", ha="center", weight="bold")
    axes[2].set_xticks(list(x), [LABELS[r["mode"]].replace(" ", "\n", 1) for r in rows], fontsize=10.5)
    axes[2].set_ylim(0, 10800)
    axes[2].set_title("Students with a seat at the end", loc="left", fontsize=12.5)
    fig.suptitle("10,000 students driven by distributed Locust (1 master, 4 workers), 8 connections per pod",
                 x=0.01, ha="left", fontsize=13.5, weight="bold")
    fig.tight_layout()
    for ext in ("pdf", "png"):
        fig.savefig(root / f"locust-opening.{ext}", dpi=200)
    for r in rows:
        print(r)


if __name__ == "__main__":
    main(sys.argv[1])
