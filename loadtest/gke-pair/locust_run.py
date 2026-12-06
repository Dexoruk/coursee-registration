"""The same 10,000-student opening, driven by distributed Locust (1 master, 4 workers).

Usage: POOL=8 python loadtest/gke-pair/locust_run.py ROUND MODE   (MODE: c8 | fh | f6; a round label not
used by opening_run.py). Reuses the app, sampler, audit and cleanup steps of opening_run.py. Locust runs loadtest/quick_add.py
(OpeningStudent) from the opening-locust image: each user signs in during spawn, waits for its
arrival slot (OPENING_EPOCH + 60 s * index / 10,000), opens the preparation page, thinks 1-6 s,
and sends one Quick Add.
"""
import csv
import gzip
import json
import re
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import opening_run as exp  # noqa: E402  (parses ROUND and MODE from argv)
from opening_run import control, get, k, log, ns, pin, put, repo, snapshot  # noqa: E402

RUN, MODE, NAME = exp.RUN, exp.MODE, exp.NAME
exp.SCHEMA = f"locust_dec06_{RUN}_{MODE}"
_unused = exp.out
exp.out = repo / __import__("os").environ.get("OUT_ROOT", "experiments/gcp-10k-locust-2026-12-06") / f"round-{RUN}" / MODE
exp.out.mkdir(parents=True, exist_ok=True)
out = exp.out
try:
    _unused.rmdir()
    _unused.parent.rmdir()
except OSError:
    pass
MASTER = f"locust-master-{MODE}"
HOST = f"http://{NAME}.{ns}.svc.cluster.local"
LEAD = 300       # seconds from launching Locust to the opening (spawn takes 200 s)
RUN_TIME = 520   # Locust run time, counted from its start (ends 220 s after the opening)


def env(epoch):
    return [{"name": "OPENING_USERS", "value": "10000"},
            {"name": "OPENING_EPOCH", "value": str(epoch)},
            {"name": "FIXTURE_PREFIX", "value": "paired"},
            {"name": "FIXTURE_PASSWORD", "valueFrom": {"secretKeyRef": {"name": NAME + "-login", "key": "fixture"}}},
            {"name": "WORKER_COUNT", "value": "4"},
            {"name": "OPENING_SCENARIO", "value": "mixed"},
            {"name": "OPENING_RESULTS", "value": "/tmp/res"}]


def job(name, role, command, cpu, memory, epoch, labels):
    ps = {"automountServiceAccountToken": False, "restartPolicy": "Never",
          "securityContext": {"runAsNonRoot": True, "seccompProfile": {"type": "RuntimeDefault"}},
          "containers": [{"name": "locust", "image": exp.LOCUST, "command": ["sh", "-c", command],
                          "securityContext": {"allowPrivilegeEscalation": False, "capabilities": {"drop": ["ALL"]}},
                          "resources": {"requests": {"cpu": cpu, "memory": memory}, "limits": {"memory": memory}},
                          "env": env(epoch), "ports": [{"containerPort": 5557}]}]}
    pin(ps, role)
    put(dict(apiVersion="batch/v1", kind="Job", metadata={"name": name}, spec={
        "completions": 1, "parallelism": 1, "backoffLimit": 0, "activeDeadlineSeconds": 1800,
        "ttlSecondsAfterFinished": 10800, "template": {"metadata": {"labels": labels}, "spec": ps}}))


def dump_files(prefix):
    return f'for f in {prefix}; do echo "==FILE $f"; cat "$f"; done; echo "==END"'


def launch(epoch):
    put(dict(apiVersion="v1", kind="Service", metadata={"name": MASTER},
             spec={"selector": {"app": MASTER}, "ports": [{"name": "locust", "port": 5557, "targetPort": 5557}]}))
    master = (f"locust -f /work/quick_add.py --master --headless --expect-workers 4 --expect-workers-max-wait 240 "
              f"--users 10000 --spawn-rate 50 --run-time {RUN_TIME}s --stop-timeout 20 --host {HOST} "
              f"--csv /tmp/out --csv-full-history --only-summary; "
              + dump_files("/tmp/out_stats.csv /tmp/out_stats_history.csv /tmp/out_failures.csv") + "; exit 0")
    job(MASTER, "load-a", master, "500m", "2Gi", epoch, {"app": MASTER, "locust-run": NAME})
    worker = (f"locust -f /work/quick_add.py --worker --master-host {MASTER}.{ns}.svc.cluster.local; "
              + dump_files("/tmp/res/*.csv") + "; exit 0")
    for shard in range(4):
        job(f"locust-worker-{MODE}-{shard}", "load-a" if shard < 2 else "load-b", worker, "1500m", "3Gi", epoch,
            {"app": f"locust-worker-{MODE}", "locust-run": NAME})


def files(text):
    found = {}
    for block in text.split("==FILE ")[1:]:
        name, _, body = block.partition("\n")
        found[Path(name.strip()).name] = body.split("==END")[0].split("==FILE")[0]
    return found


def job_done(name):
    status = get("job", name)["status"]
    return bool(status.get("succeeded") or status.get("failed"))


def main():
    log("locust run", RUN, MODE, "schema", exp.SCHEMA, "->", out)
    exp.anchors()
    exp.app()
    k("rollout", "status", "deploy/" + NAME, "--timeout=15m")
    log("application pods ready", exp.app_pods())
    epoch = int(time.time()) + LEAD
    (out / "epoch.txt").write_text(f"{epoch}\n")
    launch(epoch)
    log("locust launched; opening at", epoch)
    while time.time() < epoch - 100:
        time.sleep(5)
    exp.start_sampler()
    while time.time() < epoch - 15:
        time.sleep(1)
    if MODE == "fh":
        hpa = get("hpa", "course-app")["spec"]
        hpa["scaleTargetRef"]["name"] = NAME
        put(dict(apiVersion="autoscaling/v2", kind="HorizontalPodAutoscaler", metadata={"name": NAME}, spec=hpa))
    before = exp.state()
    log("state 15 s before opening", before)
    with (out / "replicas.csv").open("w") as timeline:
        w = csv.writer(timeline, lineterminator="\n")
        w.writerow(["seconds_from_open", "desired", "total", "ready", "available"])
        while time.time() < epoch + RUN_TIME:
            try:
                w.writerow([round(time.time() - epoch, 1), *exp.state()])
                timeline.flush()
                if time.time() > epoch + 180 and job_done(MASTER):
                    break
            except subprocess.CalledProcessError as error:  # a failed API call must not end the run
                log("kubectl failed during the opening:", error)
            time.sleep(3)
    collect(epoch, before)


def collect(epoch, before):
    """Save Locust's statistics, the logs and the database audit, then remove the run."""
    deadline = time.time() + 300
    while not job_done(MASTER) and time.time() < deadline:
        time.sleep(5)
    master_log = k("logs", "job/" + MASTER)
    (out / "locust-master.log").write_text(master_log)
    for name, body in files(master_log).items():
        (out / ("locust_" + name.replace("out_", ""))).write_text(body)
    for shard in range(4):
        wl = k("logs", f"job/locust-worker-{MODE}-{shard}")
        for name, body in files(wl).items():
            (out / f"worker{shard}-{name}").write_text(body)
    stats = {r["Name"]: r for r in csv.DictReader((out / "locust_stats.csv").open())}
    summary = {"mode": MODE, "pool_per_pod": int(exp.POOL), "app_image": exp.IMAGE, "driver": "locust 2.46.7 distributed (1 master, 4 workers)",
               "state_before_open": before, "requests": {}}
    for name, r in stats.items():
        summary["requests"][name] = {f: r.get(f) for f in (
            "Type", "Request Count", "Failure Count", "Median Response Time", "95%", "99%", "Max Response Time")}
    log("locust", json.dumps(summary["requests"], indent=1))

    for pod in exp.app_pods():
        text = subprocess.run(["kubectl", "-n", ns, "logs", pod], capture_output=True, text=True).stdout
        with gzip.open(out / f"app-{pod}.log.gz", "wt") as f:
            f.write(text)
    slog = subprocess.run(["kubectl", "-n", ns, "logs", "job/" + exp.SAMPLER, "--tail=-1"], capture_output=True, text=True).stdout
    samples = [json.loads(x) for x in re.findall(r"DIAG_DB (\{[^\n]*?\}) \(SQL State", slog)]
    with (out / "postgres.jsonl").open("w") as f:
        for s in samples:
            s["seconds_from_open"] = round(s["epoch"] - epoch, 1)
            f.write(json.dumps(s) + "\n")
    maxconn = re.findall(r"DIAG_MAXCONN (\d+)", slog)
    summary["postgres_max_connections"] = int(maxconn[-1]) if maxconn else None

    time.sleep(30)
    k("delete", "hpa/" + NAME, "--ignore-not-found")
    k("scale", "deployment/" + NAME, "--replicas=6")
    for attempt in range(3):  # Autopilot can preempt the audit pod for a system pod
        try:
            result = snapshot(control, out, "after", exp.SCHEMA)
            break
        except RuntimeError as error:
            if "failed before recording" not in str(error) or attempt == 2:
                raise
            log("audit job failed, retrying:", error)
            job = f"audit-{out.parent.name}-{out.name}-after"
            k("delete", "job/" + job, "configmap/" + job, "--ignore-not-found", "--wait=true")
    assert result["inconsistent_sections"] == 0 and result["confirmed"] + result["seats_left"] == 41965
    summary["final_students_with_seat"] = result["students_with_seat"]
    summary["confirmed_registrations"] = result["confirmed"]
    (out / "database.json").write_text(json.dumps(result, indent=2) + "\n")
    (out / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    log("final", summary["final_students_with_seat"], summary["confirmed_registrations"])
    k("delete", "deploy/" + NAME, "svc/" + NAME, "hpa/" + NAME, "svc/" + MASTER, "job/" + MASTER,
      *[f"job/locust-worker-{MODE}-{s}" for s in range(4)],
      "job/" + exp.SAMPLER, "configmap/" + exp.SAMPLER, "configmap/" + NAME + "-migration",
      "secret/" + NAME + "-login", "--ignore-not-found", "--wait=true")
    log("cleaned up")


if __name__ == "__main__":
    if sys.argv[3:] == ["collect"]:  # finish a run whose controller stopped after the launch
        collect(int((out / "epoch.txt").read_text()), None)
    else:
        main()
