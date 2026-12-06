"""Compare the database pool change: 8 against 24 connections per application pod.

    python loadtest/gke-pair/plot_pool.py experiments/gcp-10k-pool-2026-12-06

Reads every round-*/<mode> folder (students.jsonl.gz, database.json, postgres.jsonl) and
writes pool-summary.csv, pool-comparison.pdf/.png and pool-locks.pdf/.png into that folder.
Modes: c8 = fixed 2 pods with 8 connections each (the setup of the 30-run series),
f2 / fh / f6 = fixed 2, HPA 2-6 and six ready pods with 24 connections each.
"""
import csv
import gzip
import json
import sys
from pathlib import Path
from statistics import mean

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

MODES = [("c8", "Fixed 2 pods\n8 connections"), ("f2", "Fixed 2 pods\n24 connections"),
         ("fh", "Autoscaling 2-6\n24 connections"), ("f6", "6 ready pods\n24 connections")]
COLORS = {"c8": "#94a3b8", "f2": "#0f766e", "fh": "#c2410c", "f6": "#1d4ed8"}
# Mean of the ten fixed-2 runs of the 30-run series on 5 December (8 connections per pod).
DEC05_FIXED2 = {"early": 1924.9, "final": 8301.8}


def percentile(values, p):
    if not values:
        return None
    values = sorted(values)
    return round(values[min(len(values) - 1, int(round(p / 100 * (len(values) - 1))))], 1)


def run_numbers(d):
    with gzip.open(d / "students.jsonl.gz", "rt") as f:
        rows = [json.loads(line) for line in f]
    db = json.loads((d / "database.json").read_text())
    samples = [json.loads(x) for x in (d / "postgres.jsonl").read_text().splitlines()]
    first = [s for s in samples if 0 <= s["seconds_from_open"] <= 60]
    return {
        "early": sum(1 for r in rows if "ADDED" in r.get("outcomes", []) and r.get("completed_at", 1e12) < 60000),
        "final": db["students_with_seat"],
        "registrations": db["confirmed"],
        "page_timeouts": sum(1 for r in rows if r.get("page_error") == "ReadTimeout"),
        "add_p95_s": percentile([r["add_ms"] / 1000 for r in rows if "outcomes" in r and "add_ms" in r], 95),
        "db_connections": max(s["connections"] for s in samples),
        "lock_wait_peak": max(s["lock_wait"] for s in first),
        "lock_wait_mean_0_60s": round(mean(s["lock_wait"] for s in first), 2),
        "idle_txn_mean_0_60s": round(mean(s["idle_txn"] for s in first), 2),
    }


def main(root):
    root = Path(root)
    runs, series = [], {}
    for d in sorted(root.glob("round-*/*")):
        if (d / "database.json").exists() and (d / "students.jsonl.gz").exists():
            runs.append({"round": d.parent.name, "mode": d.name, **run_numbers(d)})
            series.setdefault(d.name, []).append(
                [json.loads(x) for x in (d / "postgres.jsonl").read_text().splitlines()])
    with (root / "pool-summary.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, list(runs[0]))
        w.writeheader()
        w.writerows(runs)

    plt.rcParams.update({"font.size": 12, "axes.spines.top": False, "axes.spines.right": False})
    fig, axes = plt.subplots(1, 2, figsize=(13, 5.6))
    for ax, field, title in ((axes[0], "early", "Saw an added course within 60 s"),
                             (axes[1], "final", "Had a seat when the run ended")):
        for x, (mode, _) in enumerate(MODES):
            values = [r[field] for r in runs if r["mode"] == mode]
            if not values:
                continue
            ax.bar(x, mean(values), color=COLORS[mode], width=0.62)
            ax.scatter([x] * len(values), values, color="black", s=18, zorder=3)
            ax.text(x, mean(values) + 180, f"{mean(values):,.0f}", ha="center", fontsize=11, weight="bold")
        ax.hlines(DEC05_FIXED2[field], -0.36, 0.36, colors="black", linestyles="dashed", lw=1.2,
                  label="Fixed 2 pods, 8 connections: mean of the ten 5 December runs")
        ax.legend(loc="upper left", frameon=False, fontsize=9.5)
        ax.set_xticks(range(len(MODES)), [label for _, label in MODES], fontsize=10.5)
        ax.set_ylim(0, 10800)
        ax.set_ylabel("Students (of 10,000)")
        ax.set_title(title, loc="left", fontsize=13)
    rounds = sorted({r["round"] for r in runs})
    fig.suptitle(f"8 against 24 database connections per pod, 6 December ({len(rounds)} runs per setup; "
                 "dots are single runs)", x=0.01, ha="left", fontsize=13, weight="bold")
    fig.tight_layout()
    for ext in ("pdf", "png"):
        fig.savefig(root / f"pool-comparison.{ext}", dpi=200)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(10, 4.8))
    for mode, label in (("c8", "Fixed 2 pods, 8 connections each (16 in all)"),
                        ("f2", "Fixed 2 pods, 24 connections each (48 in all)")):
        for i, samples in enumerate(series.get(mode, [])):
            pts = [(s["seconds_from_open"], s["lock_wait"]) for s in samples if -5 <= s["seconds_from_open"] <= 120]
            ax.plot(*zip(*pts), color=COLORS[mode], lw=1.8, alpha=0.9, label=label if i == 0 else None)
    ax.axvspan(0, 60, color="#fde68a", alpha=0.35, lw=0, zorder=0)
    ax.text(48, 16, "students\narriving\n(0-60 s)", ha="center", fontsize=10, color="#92400e")
    ax.set_xlabel("Seconds after registration opened")
    ax.set_ylabel("PostgreSQL connections\nwaiting on a row lock")
    ax.set_xlim(-5, 120)
    ax.legend(loc="upper right", frameon=False, fontsize=10)
    ax.set_title("More connections moved the wait into PostgreSQL row locks", loc="left", fontsize=13, weight="bold")
    fig.tight_layout()
    for ext in ("pdf", "png"):
        fig.savefig(root / f"pool-locks.{ext}", dpi=200)
    for r in runs:
        print(r)


if __name__ == "__main__":
    main(sys.argv[1])
