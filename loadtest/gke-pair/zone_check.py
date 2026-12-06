"""Verify the experiment's node selectors and record the zones of scheduled pods."""
import json
import subprocess
from datetime import datetime, timezone

ZONE = "us-central1-a"
LABEL = "topology.kubernetes.io/zone"
NS = "course-registration"
seen = {}
zones = {}


def kubectl(*args):
    return subprocess.check_output(["kubectl", "-n", NS, *args], text=True)


def check(mode, directory, initial=False):
    if mode not in {"zone2", "zonehpa", "zone6"}:
        raise ValueError(mode)
    deployment = "burst-" + mode
    for role, selector, kind, name in [
        ("app", "app=" + deployment, "deployment", deployment),
        ("client", "job-name=" + deployment + "-load", "job", deployment + "-load")
    ]:
        if initial:
            policy = kubectl("get", kind, name, "-o", "jsonpath={.spec.template.spec.nodeSelector}")
            if json.loads(policy).get(LABEL) != ZONE:
                raise RuntimeError(f"Missing required zone on {name}")
        output = kubectl("get", "pods", "-l", selector, "-o",
                         "custom-columns=NAME:.metadata.name,NODE:.spec.nodeName,PHASE:.status.phase", "--no-headers")
        rows = [line.split() for line in output.splitlines()]
        expected = 4 if role == "client" else (6 if mode == "zone6" else 2)
        if initial and (len(rows) != expected or any(row[2] != "Running" for row in rows)):
            raise RuntimeError(f"Expected {expected} running {role} pods")
        for pod, node, _ in rows:
            if node == "<none>":
                if initial:
                    raise RuntimeError(f"Unscheduled starting pod {pod}")
                continue
            if node not in zones:
                labels = json.loads(kubectl("get", "node", node, "-o", "jsonpath={.metadata.labels}"))
                zones[node] = labels[LABEL]
            if zones[node] != ZONE:
                raise RuntimeError(f"{pod} is in {zones[node]}, expected {ZONE}")
            if pod not in seen:
                seen[pod] = dict(role=role, node=node, zone=zones[node], initial=initial,
                                 first_observed=datetime.now(timezone.utc).isoformat())
                (directory / "placement.json").write_text(json.dumps(seen, indent=2) + "\n")
