"""One 10,000-student registration opening on GKE (pool-size comparison).

Usage: python loadtest/gke-pair/opening_run.py ROUND MODE   (MODE: c8 | f2 | fh | f6)
  c8 = fixed 2 pods, 8 DB connections per pod (before the fix)
  f2 = fixed 2 pods, 24 connections   fh = HPA 2-6 pods, 24 connections   f6 = 6 ready pods, 24 connections

Based on the fixed-2 diagnosis opening.

Same workload as the matched series (10,000 pre-signed-in students, first-minute
arrivals, 4-5 choices, two app pods on one dedicated node, four load shards on two
other nodes, PostgreSQL in us-central1-a). Added: JVM GC log, Hikari pool debug
log, thread dumps at fixed seconds after opening, and a 2-second PostgreSQL sampler
that records the last SQL of every idle-in-transaction connection.
"""
import copy
import csv
import gzip
import json
import re
import secrets
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gke_control as control  # noqa: E402
from gke_control import cm, get, k, ns, put, repo  # noqa: E402

sys.path.insert(0, str(repo / "loadtest/gke-pair"))
from boundary_inventory import snapshot  # noqa: E402

RUN = sys.argv[1]            # round label, e.g. "01"
MODE = sys.argv[2]           # c8 | f2 | fh | f6
# POOL=8 in the environment runs fh and f6 with the 8 connections of the main series.
POOL = __import__("os").environ.get("POOL") or {"c8": "8", "f2": "24", "fh": "24", "f6": "24"}[MODE]
REPLICAS = 6 if MODE == "f6" else 2
NAME = "burst-" + MODE
SCHEMA = f"pool_dec06_{RUN}_{MODE}"
IMAGE = __import__("os").environ.get("IMAGE") or ("us-central1-docker.pkg.dev/cmpe48a-registration-do26/course-reg-app/course-app"
         "@sha256:8d2e12fe37d5427c0e4fd88030d1b9052a643edd726473264fc15b94d613b2b3")
LOCUST = "us-central1-docker.pkg.dev/cmpe48a-registration-do26/course-reg-app/opening-locust:2.46.7"
GROUP = "diag-dec06-"
SAMPLER = f"pool-db-sampler-{RUN}-{MODE}"
out = repo / "experiments/gcp-10k-pool-2026-12-06" / f"round-{RUN}" / MODE
out.mkdir(parents=True, exist_ok=True)


def log(*parts):
    print(time.strftime("%H:%M:%S"), *parts, flush=True)


def pin(ps, role):
    group = GROUP + role
    ps.setdefault("nodeSelector", {}).update({"topology.kubernetes.io/zone": "us-central1-a", "group": group})
    ps.setdefault("tolerations", []).append({"key": "group", "operator": "Equal", "value": group, "effect": "NoSchedule"})
    ps.setdefault("affinity", {})["podAffinity"] = {"requiredDuringSchedulingIgnoredDuringExecution": [
        {"labelSelector": {"matchLabels": {"diag-anchor": role}}, "topologyKey": "kubernetes.io/hostname"}]}


def anchors():
    existing = {p["metadata"]["name"] for p in json.loads(k("get", "pods", "-l", "diag-anchor", "-o", "json"))["items"]}
    for role in ("app", "load-a", "load-b"):
        group = GROUP + role
        if group in existing:
            continue
        put({"apiVersion": "v1", "kind": "Pod", "metadata": {"name": group, "labels": {"diag-anchor": role}}, "spec": {
            "nodeSelector": {"topology.kubernetes.io/zone": "us-central1-a", "group": group},
            "tolerations": [{"key": "group", "operator": "Equal", "value": group, "effect": "NoSchedule"}],
            "automountServiceAccountToken": False,
            "containers": [{"name": "hold", "image": "registry.k8s.io/pause:3.10",
                            "resources": {"requests": {"cpu": "500m", "memory": "512Mi"}}}]}})
    deadline = time.time() + 1200
    while time.time() < deadline:
        pods = json.loads(k("get", "pods", "-l", "diag-anchor", "-o", "json"))["items"]
        if len(pods) == 3 and all(p["status"].get("phase") == "Running" for p in pods):
            info = {}
            for p in pods:
                node = p["spec"]["nodeName"]
                labels = get("node", node)["metadata"]["labels"]
                assert labels["topology.kubernetes.io/zone"] == "us-central1-a"
                info[p["metadata"]["labels"]["diag-anchor"]] = {
                    "node": node, "instance_type": labels.get("node.kubernetes.io/instance-type")}
            assert len({v["node"] for v in info.values()}) == 3
            (out.parent / "nodes.json").write_text(json.dumps(info, indent=2) + "\n")
            log("anchors ready", info)
            return info
        time.sleep(10)
    raise TimeoutError("anchor nodes")


def app():
    k("delete", "secret", NAME + "-login", "--ignore-not-found")
    pw = secrets.token_urlsafe(24)
    encoded = subprocess.check_output(["htpasswd", "-niB", "-C", "5", "bench"], input=pw + "\n", text=True)
    encoded = encoded.strip().split(":")[1].replace("$2y$", "$2a$")
    subprocess.run(["kubectl", "-n", ns, "create", "-f", "-"], text=True, check=True, stdout=subprocess.DEVNULL,
                   input=json.dumps(dict(apiVersion="v1", kind="Secret", metadata={"name": NAME + "-login"},
                                         stringData={"fixture": pw})))
    migration = f"""ALTER TABLE registrations ALTER COLUMN id RESTART WITH {22000001000000 + 100000000 * (int(RUN) * 10 + ['c8','f2','fh','f6'].index(MODE))};
INSERT INTO users(name,email,password,role)
SELECT 'Fixture Student ' || i, 'paired' || i || '@opening.invalid', '{encoded}', 'STUDENT'
FROM generate_series(0,9999) AS i;
"""
    cm(NAME + "-migration", {"V6__isolated_students.sql": migration})
    spec = get("deploy", "course-app")["spec"]
    label = {"app": NAME}
    spec.update(replicas=REPLICAS, selector={"matchLabels": label})
    spec["template"]["metadata"] = {"labels": label}
    ps = spec["template"]["spec"]
    pin(ps, "app")
    c = ps["containers"][0]
    c["image"] = IMAGE
    c["readinessProbe"]["failureThreshold"] = 12
    extra = {
        "REGISTRATION_OPENS_AT": "2026-12-01T00:00:00Z",
        "DB_URL": f"jdbc:postgresql://10.48.1.2:5432/registration?sslmode=require&currentSchema={SCHEMA}&ApplicationName={NAME}",
        "SPRING_FLYWAY_DEFAULTSCHEMA": SCHEMA,
        "SPRING_FLYWAY_SCHEMAS": SCHEMA,
        "SPRING_FLYWAY_LOCATIONS": "classpath:db/migration,filesystem:/benchmark-migrations",
        "DB_POOL_SIZE": POOL,
    }
    c["env"] = [e for e in c["env"] if e["name"] not in extra] + [{"name": n, "value": v} for n, v in extra.items()]
    ps["volumes"].append({"name": "bench-migrations", "configMap": {"name": NAME + "-migration"}})
    c["volumeMounts"].append({"name": "bench-migrations", "mountPath": "/benchmark-migrations", "readOnly": True})
    put(dict(apiVersion="apps/v1", kind="Deployment", metadata={"name": NAME}, spec=spec))
    put(dict(apiVersion="v1", kind="Service", metadata={"name": NAME},
             spec={"selector": label, "ports": [{"name": "http", "port": 80, "targetPort": "http"}]}))


def workers():
    code = (repo / "loadtest/gke-pair/worker.py").read_text()
    allowed = '"zone2", "zonehpa", "zone6"}'
    assert allowed in code
    cm(MODE + "-worker-code", {"worker.py": code.replace(allowed, '"zone2", "zonehpa", "zone6", "c8", "f2", "fh", "f6"}')})
    pod = {"nodeSelector": {"topology.kubernetes.io/zone": "us-central1-a"}, "automountServiceAccountToken": False,
           "restartPolicy": "Never",
           "securityContext": {"runAsNonRoot": True, "seccompProfile": {"type": "RuntimeDefault"}},
           "containers": [{"name": "load", "image": LOCUST, "command": ["python", "-u", "/scenario/worker.py"],
                           "securityContext": {"allowPrivilegeEscalation": False, "capabilities": {"drop": ["ALL"]}},
                           "resources": {"requests": {"cpu": "2", "memory": "3Gi"}, "limits": {"memory": "3Gi"}},
                           "env": [{"name": "BENCH_MODE", "value": MODE},
                                   {"name": "FIXTURE_PASSWORD",
                                    "valueFrom": {"secretKeyRef": {"name": NAME + "-login", "key": "fixture"}}}],
                           "volumeMounts": [{"name": "code", "mountPath": "/scenario", "readOnly": True}]}],
           "volumes": [{"name": "code", "configMap": {"name": MODE + "-worker-code"}}]}
    for shard in range(4):
        pinned = copy.deepcopy(pod)
        pin(pinned, "load-a" if shard < 2 else "load-b")
        pinned["containers"][0]["env"].append({"name": "JOB_COMPLETION_INDEX", "value": str(shard)})
        put(dict(apiVersion="batch/v1", kind="Job", metadata={"name": f"{NAME}-load-{shard}"}, spec={
            "completions": 1, "parallelism": 1, "backoffLimit": 4,
            "podFailurePolicy": {"rules": [{"action": "Ignore", "onPodConditions": [
                {"type": "DisruptionTarget", "status": "True"}]}]},
            "activeDeadlineSeconds": 3600, "ttlSecondsAfterFinished": 10800,
            "template": {"metadata": {"labels": {"matched-load": NAME, "matched-shard": str(shard)}},
                         "spec": pinned}}))


SAMPLE = """DO $$ DECLARE v json; BEGIN
 SELECT json_build_object(
  'epoch', extract(epoch from clock_timestamp()),
  'connections', count(*),
  'active', count(*) FILTER (WHERE state='active'),
  'cpu_or_runnable', count(*) FILTER (WHERE state='active' AND wait_event_type IS NULL),
  'lock_wait', count(*) FILTER (WHERE state='active' AND wait_event_type='Lock'),
  'io_wait', count(*) FILTER (WHERE state='active' AND wait_event_type='IO'),
  'idle_txn', count(*) FILTER (WHERE state='idle in transaction'),
  'idle', count(*) FILTER (WHERE state='idle'),
  'idle_txn_max_s', round(coalesce(max(extract(epoch from clock_timestamp()-state_change)) FILTER (WHERE state='idle in transaction'),0)::numeric,3),
  'xact_max_s', round(coalesce(max(extract(epoch from clock_timestamp()-xact_start)),0)::numeric,3),
  'idle_txn_last_sql', (SELECT coalesce(json_object_agg(q, n), '{}'::json) FROM (
      SELECT left(regexp_replace(query, '\\s+', ' ', 'g'), 110) AS q, count(*) AS n
      FROM pg_stat_activity WHERE datname=current_database() AND application_name='APP' AND state='idle in transaction'
      GROUP BY 1 ORDER BY 2 DESC LIMIT 6) t),
  'active_waits', (SELECT coalesce(json_object_agg(w, n), '{}'::json) FROM (
      SELECT coalesce(wait_event_type||':'||wait_event, 'cpu') AS w, count(*) AS n
      FROM pg_stat_activity WHERE datname=current_database() AND application_name='APP' AND state='active'
      GROUP BY 1) t)
 ) INTO v
 FROM pg_stat_activity WHERE datname=current_database() AND application_name='APP';
 RAISE WARNING 'DIAG_DB %', v; END $$;
 SELECT pg_sleep(2);
""".replace("APP", NAME)


def start_sampler():
    cm(SAMPLER, {"afterMigrate.sql": "DO $$ BEGIN RAISE WARNING 'DIAG_MAXCONN %', current_setting('max_connections'); END $$;\n" + SAMPLE * 160, "afterMigrate.sql.conf": "executeInTransaction=false"})
    template = get("deploy", "course-app")["spec"]["template"]
    template["metadata"] = {"labels": {"app": SAMPLER}}
    ps = template["spec"]
    ps["restartPolicy"] = "Never"
    ps["nodeSelector"] = {"topology.kubernetes.io/zone": "us-central1-a"}
    ps["volumes"].append({"name": "observation", "configMap": {"name": SAMPLER}})
    c = ps["containers"][0]
    for probe in ("readinessProbe", "livenessProbe", "startupProbe"):
        c.pop(probe, None)
    c["volumeMounts"].append({"name": "observation", "mountPath": "/observation", "readOnly": True})
    config = {"REGISTRATION_OPENS_AT": "2026-12-01T00:00:00Z", "RECEIPTS_ENABLED": "false",
              "DB_URL": "jdbc:postgresql://10.48.1.2:5432/registration?sslmode=require&currentSchema=match_dec05_sampler&ApplicationName=study-observer",
              "SPRING_FLYWAY_SCHEMAS": "match_dec05_sampler", "SPRING_FLYWAY_DEFAULTSCHEMA": "match_dec05_sampler",
              "SPRING_FLYWAY_LOCATIONS": "classpath:db/migration,filesystem:/observation"}
    c["env"] = [e for e in c["env"] if e["name"] not in config] + [dict(name=n, value=v) for n, v in config.items()]
    put({"apiVersion": "batch/v1", "kind": "Job", "metadata": {"name": SAMPLER},
         "spec": {"activeDeadlineSeconds": 1500, "ttlSecondsAfterFinished": 3600, "backoffLimit": 0, "template": template}})
    deadline = time.time() + 900
    while time.time() < deadline:
        logs = subprocess.run(["kubectl", "-n", ns, "logs", "job/" + SAMPLER, "--tail=50"], capture_output=True, text=True).stdout
        if "DIAG_DB" in logs:
            log("database sampler is recording")
            return
        time.sleep(5)
    raise TimeoutError("sampler never started")


def worker_pods():
    return json.loads(k("get", "pods", "-l", "matched-load=" + NAME, "-o", "json"))["items"]


def app_pods():
    pods = json.loads(k("get", "pods", "-l", "app=" + NAME, "-o", "json"))["items"]
    return [p["metadata"]["name"] for p in pods if p["status"].get("phase") == "Running"
            and not p["metadata"].get("deletionTimestamp")]


def is_ready(p):
    if p["status"].get("phase") != "Running":
        return False
    return "READY " in k("logs", p["metadata"]["name"], "--tail=4")


def state():
    dep = get("deploy", NAME)
    s = dep["status"]
    return (dep["spec"]["replicas"], s.get("replicas", 0), s.get("readyReplicas", 0), s.get("availableReplicas", 0))


def dump(epoch, second, record):
    while time.time() < epoch + second:
        time.sleep(0.05)
    def one(pod):
        sent = time.time() - epoch
        result = subprocess.run(["kubectl", "-n", ns, "exec", pod, "--", "sh", "-c", "kill -3 1"],
                                capture_output=True, text=True)
        time.sleep(4)
        text = subprocess.run(["kubectl", "-n", ns, "logs", pod, "--since=9s"], capture_output=True, text=True).stdout
        (out / f"dump-t{second:02d}-{pod}.txt").write_text(text)
        record.append({"second": second, "pod": pod, "sent_s": round(sent, 2), "exec_rc": result.returncode,
                       "full_dump": "Full thread dump" in text})
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(one, app_pods()))


def main():
    log("run", RUN, "schema", SCHEMA, "->", out)
    anchors()
    app()
    k("rollout", "status", "deploy/" + NAME, "--timeout=15m")
    log("application pods ready", app_pods())
    workers()
    log("waiting for 10,000 real student logins")
    deadline = time.time() + 2700
    with ThreadPoolExecutor(4) as pool:
        while time.time() < deadline:
            pods = worker_pods()
            if len(pods) == 4 and all(pool.map(is_ready, pods)):
                break
            time.sleep(8)
        else:
            raise TimeoutError("logins")
    log("10,000 signed in")
    start_sampler()
    time.sleep(75)
    if MODE == "fh":
        hpa = get("hpa", "course-app")["spec"]
        hpa["scaleTargetRef"]["name"] = NAME
        put(dict(apiVersion="autoscaling/v2", kind="HorizontalPodAutoscaler", metadata={"name": NAME}, spec=hpa))
    if state() != (REPLICAS,) * 4:
        raise RuntimeError(f"expected {REPLICAS} ready pods, saw {state()}")
    pods = worker_pods()
    with ThreadPoolExecutor(4) as pool:
        if len(pods) != 4 or not all(pool.map(is_ready, pods)):
            raise RuntimeError("worker group changed; no burst released")
    placement = {p: get("pod", p)["spec"]["nodeName"] for p in app_pods()}
    placement.update({p["metadata"]["name"]: p["spec"]["nodeName"] for p in pods})
    (out / "placement.json").write_text(json.dumps(placement, indent=2) + "\n")
    epoch = int(time.time()) + 15
    (out / "epoch.txt").write_text(f"{epoch}\n")

    def send(p):
        k("exec", p["metadata"]["name"], "--", "python", "-c",
          f"from pathlib import Path; p=Path('/tmp/burst-starting'); p.write_text('{epoch}'); p.rename('/tmp/burst-epoch')")
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(send, pods))
    log("opening at", epoch)
    with (out / "replicas.csv").open("w") as timeline:
        w = csv.writer(timeline, lineterminator="\n")
        w.writerow(["seconds_from_open", "desired", "total", "ready", "available"])
        while time.time() < epoch + 330:
            w.writerow([round(time.time() - epoch, 1), *state()])
            timeline.flush()
            pods = worker_pods()
            if any(p["status"].get("phase") == "Failed" for p in pods):
                raise RuntimeError("worker failed during burst")
            if (MODE != "fh" or time.time() >= epoch + 180) and len(pods) == 4 and all(
                    p["status"].get("phase") == "Succeeded" for p in pods):
                break
            time.sleep(3)
        else:
            raise TimeoutError("burst did not end")

    rows = []
    for p in pods:
        lines = k("logs", p["metadata"]["name"]).splitlines()
        if not any(line.startswith("DONE ") for line in lines):
            raise RuntimeError("missing worker summary")
        rows += [json.loads(line[4:]) for line in lines if line.startswith("ROW ")]
    rows.sort(key=lambda r: r["student"])
    assert [r["student"] for r in rows] == list(range(10000))
    with gzip.open(out / "students.jsonl.gz", "wt") as f:
        for r in rows:
            f.write(json.dumps(r, separators=(",", ":")) + "\n")
    early = sum(1 for r in rows if "ADDED" in r.get("outcomes", []) and r.get("completed_at", 10**9) < 60000)
    summary = {"students": len(rows), "page_ok": sum(1 for r in rows if r.get("page_ok")),
               "page_errors": {}, "add_ok": sum(1 for r in rows if "outcomes" in r),
               "early_saw_added_before_60s": early}
    for r in rows:
        if "page_error" in r:
            summary["page_errors"][r["page_error"]] = summary["page_errors"].get(r["page_error"], 0) + 1
    log("students", summary)

    for pod in app_pods():
        text = subprocess.run(["kubectl", "-n", ns, "logs", pod], capture_output=True, text=True).stdout
        with gzip.open(out / f"app-{pod}.log.gz", "wt") as f:
            f.write(text)
    slog = subprocess.run(["kubectl", "-n", ns, "logs", "job/" + SAMPLER, "--tail=-1"], capture_output=True, text=True).stdout
    samples = [json.loads(x) for x in re.findall(r"DIAG_DB (\{[^\n]*?\}) \(SQL State", slog)]
    with (out / "postgres.jsonl").open("w") as f:
        for s in samples:
            s["seconds_from_open"] = round(s["epoch"] - epoch, 1)
            f.write(json.dumps(s) + "\n")
    maxconn = re.findall(r"DIAG_MAXCONN (\d+)", slog)
    summary["postgres_max_connections"] = int(maxconn[-1]) if maxconn else None
    summary["pool_per_pod"] = int(POOL)
    summary["mode"] = MODE
    log("database samples", len(samples), "max_connections", summary["postgres_max_connections"])
    events = json.loads(k("get", "events", "--field-selector", "reason=Unhealthy", "-o", "json"))["items"]
    probes = [{"pod": e["involvedObject"]["name"], "first": e.get("firstTimestamp"), "last": e.get("lastTimestamp"),
               "count": e.get("count", 1), "message": e.get("message", "")[:200]}
              for e in events if e["involvedObject"]["name"].startswith(NAME + "-")]
    (out / "readiness-events.json").write_text(json.dumps(probes, indent=2) + "\n")

    time.sleep(30)
    k("delete", "hpa/" + NAME, "--ignore-not-found")
    k("scale", "deployment/" + NAME, "--replicas=6")
    result = snapshot(control, out, "after", SCHEMA)
    assert result["inconsistent_sections"] == 0 and result["confirmed"] + result["seats_left"] == 41965
    summary["final_students_with_seat"] = result["students_with_seat"]
    summary["confirmed_registrations"] = result["confirmed"]
    (out / "database.json").write_text(json.dumps(result, indent=2) + "\n")
    (out / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    log("final", summary)
    k("delete", "deploy/" + NAME, "svc/" + NAME, "hpa/" + NAME, *[f"job/{NAME}-load-{s}" for s in range(4)],
      "job/" + SAMPLER, "configmap/" + SAMPLER, "configmap/" + NAME + "-migration",
      "configmap/" + MODE + "-worker-code", "secret/" + NAME + "-login", "--ignore-not-found", "--wait=true")
    log("cleaned up; anchor nodes kept for the next runs")


if __name__ == "__main__":
    main()
