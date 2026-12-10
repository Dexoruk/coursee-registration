"""kubectl helpers for the diagnosis run (same interface boundary_inventory.snapshot expects)."""
import json
import os
import subprocess
from pathlib import Path

# Uses the current KUBECONFIG (gcloud container clusters get-credentials course-reg ...).
# The defaults are the team project used in the report. For another project set
# PROJECT, and DB_HOST to `terraform -chdir=infra output -json deployment`'s database_host.
PROJECT = os.environ.get("PROJECT", "cmpe48a-registration-do26")
REGISTRY = f"us-central1-docker.pkg.dev/{PROJECT}/course-reg-app"
DB_HOST = os.environ.get("DB_HOST", "10.48.1.2")
os.environ["CLOUDSDK_CORE_PROJECT"] = PROJECT
repo = Path(__file__).resolve().parents[2]
ns = "course-registration"


def k(*args, input=None):
    return subprocess.check_output(["kubectl", "-n", ns, *args], input=input, text=True)


def put(obj):
    print(k("apply", "-f", "-", input=json.dumps(obj)).strip(), flush=True)


def get(kind, name):
    return json.loads(k("get", kind, name, "-o", "json"))


def cm(name, data):
    put(dict(apiVersion="v1", kind="ConfigMap", metadata={"name": name}, data=data))
