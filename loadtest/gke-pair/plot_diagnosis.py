"""Chart the fixed-2 diagnosis opening: request threads and PostgreSQL connections.

Reads the thread dumps and the 2-second PostgreSQL samples recorded by the diagnosis
run and writes diagnosis.json, diagnosis.pdf and diagnosis.png into the run folder.

    python loadtest/gke-pair/plot_diagnosis.py experiments/gcp-10k-diagnosis-2026-12-06/run-r1/diag2
"""
import gzip
import json
import re
import sys
from collections import Counter
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

WAIT_LOAD = "Waiting for a connection: read login session"
WAIT_SAVE = "Waiting for a connection: write login session"
WAIT_WORK = "Waiting for a connection: page or Quick Add query"
WORKING = "Holding a connection"
ORDER = [WAIT_LOAD, WAIT_SAVE, WAIT_WORK, WORKING]
COLORS = {WAIT_LOAD: "#c2410c", WAIT_SAVE: "#f59e0b", WAIT_WORK: "#94a3b8", WORKING: "#0f766e"}


def classify(frames):
    stack = "\n".join(frames)
    if "HikariPool.getConnection" in stack:
        if "JdbcIndexedSessionRepository.save" in stack or "commitSession" in stack:
            return WAIT_SAVE
        if "JdbcIndexedSessionRepository" in stack:
            return WAIT_LOAD
        return WAIT_WORK
    if "TaskQueue.take" in stack or "TaskQueue.poll" in stack or "Poller.run" in stack or "Net.accept" in stack:
        return None  # idle worker, poller or acceptor
    return WORKING


def threads(path):
    text = gzip.open(path, "rt").read() if path.suffix == ".gz" else path.read_text()
    text = text[text.find("Full thread dump"):]
    for block in re.split(r'\n(?=")', text):
        lines = block.splitlines()
        if lines and lines[0].startswith('"http-nio'):
            yield [line for line in lines if line.strip().startswith("at ")]


def main(run):
    run = Path(run)
    per_second = {}
    for dump in sorted(run.glob("dump-t*-*.txt*")):
        second = int(dump.name[6:8])
        counts = per_second.setdefault(second, Counter())
        for frames in threads(dump):
            kind = classify(frames)
            if kind:
                counts[kind] += 1
    pods = len({p.name[9:].split(".")[0] for p in run.glob("dump-t*-*.txt*")})
    seconds = sorted(per_second)
    samples = [json.loads(line) for line in (run / "postgres.jsonl").read_text().splitlines()]
    samples = [s for s in samples if -5 <= s["seconds_from_open"] <= 90]
    totals = Counter()
    for counts in per_second.values():
        totals.update(counts)
    waiting = sum(totals[k] for k in (WAIT_LOAD, WAIT_SAVE, WAIT_WORK))
    summary = {
        "pods": pods,
        "dump_seconds": seconds,
        "request_threads_per_dump_and_pod": {str(s): {k: round(per_second[s][k] / pods, 1) for k in ORDER} for s in seconds},
        "thread_observations": {k: totals[k] for k in ORDER},
        "waiting_share_for_session": round((totals[WAIT_LOAD] + totals[WAIT_SAVE]) / waiting, 3),
        "postgres_first_60s_mean": {
            field: round(sum(s[field] for s in samples if 0 <= s["seconds_from_open"] <= 60)
                         / max(1, sum(1 for s in samples if 0 <= s["seconds_from_open"] <= 60)), 2)
            for field in ("connections", "active", "idle_txn", "idle", "lock_wait")},
    }
    (run / "diagnosis.json").write_text(json.dumps(summary, indent=2) + "\n")

    plt.rcParams.update({"font.size": 12, "axes.spines.top": False, "axes.spines.right": False})
    fig, (left, right) = plt.subplots(1, 2, figsize=(13, 6.2), gridspec_kw={"width_ratios": [1.1, 1]})
    bottom = [0.0] * len(seconds)
    for kind in ORDER:
        values = [per_second[s][kind] / pods for s in seconds]
        left.bar([f"{s} s" for s in seconds], values, bottom=bottom, color=COLORS[kind], label=kind, width=0.65)
        bottom = [b + v for b, v in zip(bottom, values)]
    left.set_title("What each pod's request threads were doing", loc="left", fontsize=13)
    left.set_ylabel("Request threads per pod (of 200)")
    left.set_xlabel("Time after registration opened")
    left.legend(loc="upper center", bbox_to_anchor=(0.5, -0.16), ncol=2, fontsize=9.5, frameon=False)
    left.set_ylim(0, 215)

    t = [s["seconds_from_open"] for s in samples]
    right.axvspan(0, 60, color="#fde68a", alpha=0.35, lw=0, zorder=0)
    right.stackplot(t, [s["active"] for s in samples], [s["idle_txn"] for s in samples], [s["idle"] for s in samples],
                    colors=["#0f766e", "#5eead4", "#e2e8f0"],
                    labels=["Running a query", "Between queries of a transaction", "Idle"], zorder=2, alpha=0.95)
    right.text(30, 16.8, "students arriving (0-60 s)", ha="center", fontsize=10, color="#92400e")
    right.set_title("PostgreSQL side: the 16 app connections", loc="left", fontsize=13)
    right.set_ylabel("Connections")
    right.set_xlabel("Seconds after registration opened")
    right.set_ylim(0, 18)
    right.set_xlim(-5, 90)
    right.legend(loc="upper center", bbox_to_anchor=(0.5, -0.16), ncol=3, fontsize=9.5, frameon=False)
    fig.suptitle("Fixed 2 pods, 8 database connections per pod, 10,000 students", x=0.01, ha="left",
                 fontsize=14, weight="bold")
    fig.tight_layout()
    for ext in ("pdf", "png"):
        fig.savefig(run / f"diagnosis.{ext}", dpi=200)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main(sys.argv[1])
