"""Run one quarter of the paired GKE opening and emit anonymous observations."""
from gevent import monkey
monkey.patch_all()

import json
import os
from pathlib import Path
import random
import sys
import time
import uuid

import gevent
from gevent.pool import Pool
import requests

# Reuse the same deterministic choices and form fields as the Locust scenario.
sys.path.insert(0, "/work")
from quick_add import CSRF, PAGE_CSRF, choices_for

mode = os.environ["BENCH_MODE"]
if mode not in {"fixed", "hpa", "warm6", "grace6", "tuned6", "tuned2", "tunedhpa", "zone2", "zonehpa", "zone6"}:
    raise ValueError("Unknown course benchmark")
host = f"http://burst-{mode}.course-registration.svc.cluster.local"
shard = int(os.environ["JOB_COMPLETION_INDEX"])
students = list(range(shard, 10000, 4))
sessions = {}
rows = {}


def login(i):
    for attempt in range(6):
        session = requests.Session()
        try:
            page = session.get(host + "/login", timeout=30)
            page.raise_for_status()
            csrf = CSRF.search(page.text)[1]
            response = session.post(host + "/login", data={
                "username": f"paired{i}@opening.invalid",
                "password": os.environ["FIXTURE_PASSWORD"], "_csrf": csrf,
            }, allow_redirects=False, timeout=45)
            if response.status_code == 302 and "error" not in response.headers["Location"]:
                session.close()
                sessions[i] = session
                return
        except (requests.RequestException, TypeError, KeyError):
            pass
        session.close()
        gevent.sleep(1 + attempt)
    raise RuntimeError(f"Student {i} could not sign in")


def ms():
    return round(time.time() * 1000)


def submit(i, epoch):
    session = sessions[i]
    choices = choices_for(i, False)
    row = {"student": i, "choices": len(choices)}
    rows[i] = row
    gevent.sleep(max(0, epoch + 60*i/10000 - time.time()))
    row["page_at"] = ms() - epoch*1000
    start = time.monotonic()
    try:
        response = session.get(host + "/courses", timeout=(8,45))
        row["page_status"] = response.status_code
        token = PAGE_CSRF.search(response.text)
        if response.status_code != 200 or not token:
            return
        row["page_ok"] = True
    except requests.RequestException as exc:
        row["page_error"] = type(exc).__name__
        return
    finally:
        row["page_ms"] = round(1000*(time.monotonic()-start))
    gevent.sleep(random.Random(i).uniform(1,6))
    row["add_at"] = ms() - epoch*1000
    start = time.monotonic()
    try:
        response = session.post(host + "/quick-add", headers={"X-CSRF-TOKEN":token[1]},
                                json={"requestId":str(uuid.uuid4()), "choices":choices}, timeout=(8,60))
        row["add_status"] = response.status_code
        if response.status_code != 200:
            return
        decisions = response.json()
        if [d["choice"] for d in decisions] != choices:
            return
        outcomes = [d["status"] for d in decisions]
        if any(status not in {"ADDED","CONSENT_REQUIRED","SECTION_FULL"} for status in outcomes):
            return
        row["outcomes"] = outcomes
        row["completed_at"] = ms() - epoch*1000
    except (requests.RequestException, ValueError, KeyError, TypeError) as exc:
        row["add_error"] = type(exc).__name__
    finally:
        row["add_ms"] = round(1000*(time.monotonic()-start))
        session.close()


def main():
    pool = Pool(12)
    pool.map(login, students)
    if len(sessions) != len(students):
        raise RuntimeError("Incomplete preauthentication")
    print("READY", shard, len(sessions), flush=True)
    gate = Path("/tmp/burst-epoch")
    while not gate.exists():
        gevent.sleep(0.2)
    epoch = int(gate.read_text())
    if epoch - time.time() < 1:
        raise RuntimeError("Start signal missed")
    tasks = [gevent.spawn(submit, i, epoch) for i in students]
    gevent.joinall(tasks, raise_error=True)
    for i in students:
        print("ROW", json.dumps(rows[i], separators=(",",":")))
    print("DONE", shard, len(rows), flush=True)


if __name__ == "__main__":
    main()
