"""Compare the old Quick Add (one transaction for the whole batch) with the fixed one (one short
transaction per choice). Both rounds are driven by distributed Locust on 6 December with 8
database connections per pod.

    python loadtest/gke-pair/plot_lockfix.py experiments/gcp-10k-locust-2026-12-06 \
        experiments/gcp-10k-lockfix-2026-12-06

Writes lockfix-summary.csv and lockfix-comparison.pdf/.png into the second folder.
"""
import csv
import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

SETUPS = [("c8", "Fixed 2 pods"), ("fh", "Autoscaling 2-6"), ("f6", "6 ready pods")]
PAGE, ADD = "Opening / preparation", "Opening / Quick Add"


def run(d):
    stats = {r["Name"]: r for r in csv.DictReader((d / "locust_stats.csv").open())}
    db = json.loads((d / "database.json").read_text())
    answered_60 = 0
    for f in d.glob("worker*-arrivals-*.csv"):
        for r in csv.DictReader(f.open()):
            if r["stage"] == "add_completed" and int(r["second"]) < 60:
                answered_60 += int(r["count"])
    page, add = stats[PAGE], stats[ADD]
    samples = [json.loads(x) for x in (d / "postgres.jsonl").read_text().splitlines()]
    first = [s for s in samples if 0 <= s["seconds_from_open"] <= 60]
    return {
        "lock_wait_mean_0_60s": round(sum(s["lock_wait"] for s in first) / len(first), 2),
        "idle_txn_mean_0_60s": round(sum(s["idle_txn"] for s in first) / len(first), 2),
        "answer_within_60s": answered_60,
        "seat_at_end": db["students_with_seat"],
        "registrations": db["confirmed"],
        "page_requests": int(page["Request Count"]),
        "page_failures": int(page["Failure Count"]),
        "add_requests": int(add["Request Count"]),
        "add_failures": int(add["Failure Count"]),
        "add_median_s": float(add["Median Response Time"]) / 1000,
        "add_p95_s": float(add["95%"]) / 1000,
        "page_median_s": float(page["Median Response Time"]) / 1000,
        "page_p95_s": float(page["95%"]) / 1000,
    }


def latest(root, mode):
    found = sorted(p for p in root.glob(f"round-*/{mode}") if (p / "database.json").exists())
    return found[-1] if found else None


def main(old_root, new_root):
    old_root, new_root = Path(old_root), Path(new_root)
    rows = []
    for mode, label in SETUPS:
        for version, root in (("old", old_root), ("fixed", new_root)):
            d = latest(root, mode)
            if d:
                rows.append({"setup": label, "mode": mode, "quick_add": version,
                             "folder": str(d.relative_to(d.parents[2])), **run(d)})
    with (new_root / "lockfix-summary.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, list(rows[0]))
        w.writeheader()
        w.writerows(rows)

    plt.rcParams.update({"font.size": 12, "axes.spines.top": False, "axes.spines.right": False})
    fig, axes = plt.subplots(1, 3, figsize=(15, 5))
    colors = {"old": "#94a3b8", "fixed": "#0f766e"}
    for ax, field, title, top in (
            (axes[0], "answer_within_60s", "Got a Quick Add answer within 60 s", 10800),
            (axes[1], "seat_at_end", "Had a seat when the run ended", 10800),
            (axes[2], "lock_wait_mean_0_60s", "Connections waiting on a row lock\n(mean, first 60 s)", 14)):
        for i, (mode, label) in enumerate(SETUPS):
            for j, version in enumerate(("old", "fixed")):
                r = next((r for r in rows if r["mode"] == mode and r["quick_add"] == version), None)
                if r is None:
                    continue
                x = i + (j - 0.5) * 0.38
                ax.bar(x, r[field], width=0.36, color=colors[version],
                       label={"old": "Original: one transaction per batch", "fixed": "Changed: one transaction per choice"}[version] if i == 0 else None)
                text = f"{r[field]:,.0f}" if field != "lock_wait_mean_0_60s" else f"{r[field]:.1f}"
                ax.text(x, r[field] + top * 0.012, text, ha="center", fontsize=9.5, weight="bold")
        ax.set_xticks(range(len(SETUPS)), [label for _, label in SETUPS], fontsize=10.5)
        ax.set_ylim(0, top)
        ax.set_title(title, loc="left", fontsize=12.5)
    axes[0].set_ylabel("Students (of 10,000)")
    axes[0].legend(frameon=False, fontsize=10, loc="upper left")
    fig.suptitle("Shorter Quick Add transactions removed the lock waits but served fewer students", x=0.01, ha="left", fontsize=13.5, weight="bold")
    fig.tight_layout()
    for ext in ("pdf", "png"):
        fig.savefig(new_root / f"lockfix-comparison.{ext}", dpi=200)
    for r in rows:
        print(r)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
