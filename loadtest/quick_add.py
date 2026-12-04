"""One opening per run. Run only against the team's isolated course deployment."""

import csv
from collections import Counter
from pathlib import Path
import itertools
import os
import random
import re
import time
import uuid

import gevent
from locust import HttpUser, events, task
from locust.exception import StopUser

COURSES = {
    "CMPE": ["150", "160", "220", "250", "343"],
    "EE": ["210", "212", "214", "241", "244"],
    "IE": ["201", "202", "255", "256", "306"],
    "CE": ["101", "111", "202", "211", "212"],
    "CHE": ["110", "201", "211", "222", "232"],
    "ME": ["120", "242", "244", "263", "303"],
}
sequence = itertools.count()
CSRF = re.compile(r'<input[^>]*name="_csrf"[^>]*value="([^"]+)"')
PAGE_CSRF = re.compile(r'<meta name="_csrf" content="([^"]+)"')

arrivals = Counter()


@events.test_stop.add_listener
def save_arrivals(environment, **kwargs):
    directory = os.getenv("OPENING_RESULTS")
    if directory and arrivals:
        target = Path(directory)
        target.mkdir(parents=True, exist_ok=True)
        with (target / f"arrivals-{os.getpid()}.csv").open("w", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow(["second", "stage", "count"])
            for (second, stage), count in sorted(arrivals.items()):
                writer.writerow([second, stage, count])


def mark(stage, epoch):
    arrivals[int(time.time() - epoch), stage] += 1


def choices_for(index, race):
    if race:
        section = int(os.getenv("RACE_SECTION", "39"))
        return [{"department": "ME", "code": "120", "section": section}]
    dept = list(COURSES)[index % 6]
    rng = random.Random(index)
    codes = rng.sample(COURSES[dept], 4 + index % 2)
    choices = [
        {"department": dept, "code": code, "section": rng.randint(1, 40)}
        for code in codes
    ]
    if index % 4 == 0:
        # CMPE 150 meets on Monday. Replace the student's other Monday slot if present.
        slot = codes.index(COURSES[dept][0]) if COURSES[dept][0] in codes else 0
        choices[slot] = {"department": "CMPE", "code": "150", "section": 1}
    return choices


class OpeningStudent(HttpUser):
    def on_start(self):
        runner = self.environment.runner
        workers = int(os.getenv("WORKER_COUNT", "1"))
        self.index = next(sequence) * workers + max(
            0, getattr(runner, "worker_index", 0)
        )
        self.total = int(os.environ["OPENING_USERS"])
        self.start_at = float(os.environ["OPENING_EPOCH"])
        if self.index >= self.total:
            raise StopUser()
        prefix = os.environ["FIXTURE_PREFIX"]
        email = f"{prefix}{self.index}@opening.invalid"
        password = os.environ["FIXTURE_PASSWORD"]
        for attempt in range(3):
            if self.sign_in(email, password):
                # Keep the session cookie, release idle TCP connections during the wait.
                self.client.close()
                return
            gevent.sleep((attempt + 1) * 2)
        raise StopUser()

    def sign_in(self, email, password):
        with self.client.get(
            "/login", name="Setup / login page", catch_response=True, timeout=30
        ) as r:
            token = CSRF.search(r.text)
            if r.status_code != 200 or not token:
                r.failure(f"Login page unavailable (HTTP {r.status_code})")
                return False
        with self.client.post(
            "/login",
            data={"username": email, "password": password, "_csrf": token[1]},
            allow_redirects=False,
            name="Setup / sign in",
            timeout=30,
            catch_response=True,
        ) as r:
            if r.status_code != 302 or "error" in r.headers.get("Location", ""):
                r.failure(f"Preauthentication failed (HTTP {r.status_code})")
                return False
        return True

    @task
    def prepare(self):
        race = os.getenv("OPENING_SCENARIO", "mixed") == "race"
        offset = 0 if race else 60 * self.index / self.total
        planned = self.start_at + offset
        delay = planned - time.time()
        if delay < -2:
            self.environment.events.request.fire(
                request_type="Setup",
                name="Missed arrival slot",
                response_time=-delay * 1000,
                response_length=0,
                exception=RuntimeError("Preauthentication late"),
            )
            raise StopUser()
        gevent.sleep(max(0, delay))
        mark("page_sent", self.start_at)
        with self.client.get(
            "/courses", name="Opening / preparation", timeout=45, catch_response=True
        ) as page:
            csrf = PAGE_CSRF.search(page.text)
            if page.status_code != 200 or not csrf:
                page.failure("Preparation page unavailable")
                raise StopUser()
        if not race:
            gevent.sleep(random.Random(self.index).uniform(1, 6))
        choices = choices_for(self.index, race)
        mark("add_sent", self.start_at)
        with self.client.post(
            "/quick-add",
            name="Opening / Quick Add",
            headers={"X-CSRF-TOKEN": csrf[1]},
            json={"requestId": str(uuid.uuid4()), "choices": choices},
            timeout=60,
            catch_response=True,
        ) as response:
            if response.status_code == 200:
                try:
                    rows = response.json()
                    if len(rows) != len(choices):
                        raise ValueError()
                    for choice, row in zip(choices, rows):
                        status = row["status"]
                        if row["choice"] != choice or status not in (
                            "ADDED",
                            "CONSENT_REQUIRED",
                            "SECTION_FULL",
                        ):
                            raise ValueError()
                        self.environment.events.request.fire(
                            request_type="Choice",
                            name=status,
                            response_time=0,
                            response_length=0,
                            exception=None,
                        )
                    mark("add_completed", self.start_at)
                except (KeyError, ValueError, TypeError):
                    response.failure("Unexpected registration outcome")
        raise StopUser()
