"""Run the inventory SQL in a dedicated Job before or after a load test.

The measured application mounts only its fixture migration. The audit Job also
mounts the inventory callback and uses the same database configuration as the
application. Only the post-test Job waits for receipt publishing.
"""
import copy
import json
import re
import time
from pathlib import Path


WAIT_FOR_RECEIPTS = """
DO $$
BEGIN
    FOR n IN 1..240 LOOP
        IF NOT EXISTS (SELECT 1 FROM receipt_outbox LIMIT 1) THEN
            RETURN;
        END IF;
        PERFORM pg_sleep(3);
    END LOOP;
    RAISE EXCEPTION 'Receipt publishing exceeded 12 minutes';
END $$;
"""


def snapshot(control, directory, phase, schema):
    if phase not in ("before", "after"):
        raise ValueError(phase)
    mode = directory.name
    block = directory.parent.name
    app = "burst-" + mode
    job = f"audit-{block}-{mode}-{phase}"
    template = copy.deepcopy(control.get("deployment", app)["spec"]["template"])
    template["metadata"] = {"labels": {"app": job, "inventory-phase": phase}}
    spec = template["spec"]
    spec.pop("affinity", None)
    spec["nodeSelector"] = {"topology.kubernetes.io/zone": "us-central1-a"}
    spec["tolerations"] = [item for item in spec.get("tolerations", []) if item.get("key") != "group"]
    spec["restartPolicy"] = "Never"
    container = spec["containers"][0]
    for field in ("startupProbe", "readinessProbe", "livenessProbe"):
        container.pop(field, None)
    env = {item["name"]: item for item in container["env"]}
    if schema not in env["DB_URL"]["value"]:
        raise ValueError("Audit Job schema does not match the test")
    env["SPRING_FLYWAY_LOCATIONS"]["value"] += ",filesystem:/inventory"
    env["RECEIPTS_ENABLED"] = {"name": "RECEIPTS_ENABLED", "value": "false"}
    container["env"] = list(env.values())
    spec["volumes"].append({"name": "inventory", "configMap": {"name": job}})
    container["volumeMounts"].append({"name": "inventory", "mountPath": "/inventory", "readOnly": True})

    sql = Path(__file__).with_name("inventory.sql").read_text()
    if phase == "after":
        sql = WAIT_FOR_RECEIPTS + sql
    control.cm(job, {"afterMigrate.sql": sql, "afterMigrate.sql.conf": "executeInTransaction=false"})
    # A disconnected controller can reattach to the same named Job.
    if not control.k("get", "job/" + job, "--ignore-not-found", "-o", "name").strip():
        control.put({"apiVersion": "batch/v1", "kind": "Job", "metadata": {"name": job},
                     "spec": {"activeDeadlineSeconds": 1000, "backoffLimit": 0, "template": template}})
    deadline = time.monotonic() + 1000
    while time.monotonic() < deadline:
        pod = control.k("get", "pods", "-l", "job-name=" + job, "-o", "jsonpath={.items[*].metadata.name}").strip()
        if pod and control.get("pod", pod)["status"].get("phase") in ("Running", "Succeeded", "Failed"):
            logs = control.k("logs", pod, "--timestamps", "--tail=200")
            matches = re.findall(r"^(\S+) .*?BENCH_INVENTORY (\{[^\n]+?\}) \(SQL State", logs, re.MULTILINE)
            if matches:
                if len(matches) != 1:
                    raise RuntimeError("Repeated inventory count in audit Job")
                stamp, data = matches[0]
                result = json.loads(data)
                if result["schema"] != schema or result["sections"] != 1200:
                    raise RuntimeError("Unexpected inventory")
                if phase == "after" and result["outbox_pending"]:
                    raise RuntimeError("Pending receipts after workload")
                marker = {"phase": phase, "pod": pod, "logged_at": stamp, "schema": schema}
                (directory / f"audit-{phase}.json").write_text(json.dumps(marker, indent=2) + "\n")
                control.k("delete", "job/" + job, "configmap/" + job, "--ignore-not-found", "--wait=false")
                return result
            if control.get("pod", pod)["status"].get("phase") == "Failed":
                raise RuntimeError(f"{job} failed before recording its inventory")
        time.sleep(4)
    raise TimeoutError(job)
