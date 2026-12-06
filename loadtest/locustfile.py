"""Repeatable browse/register/drop load against the course registration API."""
import itertools
import os
import random

from locust import HttpUser, constant_pacing, task
from locust.exception import StopUser


student_numbers = itertools.count(1)
TERM = "Benchmark"


class Student(HttpUser):
    wait_time = constant_pacing(5)

    def on_start(self):
        password = os.environ["LOCUST_STUDENT_PASSWORD"]
        prefix = os.environ.get("LOCUST_STUDENT_PREFIX", "load")
        number = next(student_numbers)
        email = f"{prefix}-{number}@example.invalid"
        self.registration_id = None

        with self.client.post("/api/auth/login", json={"email": email, "password": password},
                              name="setup / login", catch_response=True) as response:
            if not response.ok:
                raise StopUser()
            self.client.headers["Authorization"] = f"Bearer {response.json()['token']}"

        with self.client.get("/api/sections", params={"term": TERM},
                             name="setup / sections", catch_response=True) as response:
            if not response.ok:
                raise StopUser()
            self.sections = [section["id"] for section in response.json()]
            if not self.sections:
                response.failure("Run against the PostgreSQL profile with a migrated catalogue")
                raise StopUser()

        with self.client.get("/api/my-registrations", name="setup / registrations", catch_response=True) as response:
            if not response.ok:
                raise StopUser()
            pending = [item["id"] for item in response.json() if item["status"] != "CANCELLED"]
        for registration_id in pending:
            dropped = self.client.delete(f"/api/registrations/{registration_id}", name="setup / cleanup")
            if not dropped.ok:
                raise StopUser()

    @task(3)
    def browse_sections(self):
        self.client.get("/api/sections", params={"term": TERM}, name="browse sections")

    @task(2)
    def change_registration(self):
        if self.registration_id is None:
            section_id = random.choice(self.sections)
            with self.client.post("/api/register", json={"sectionId": section_id},
                                  name="register for section", catch_response=True) as response:
                if response.status_code in (200, 409):
                    self.handle_registration_result(response)
        else:
            result = self.client.delete(f"/api/registrations/{self.registration_id}", name="drop section")
            if result.ok:
                self.registration_id = None

    def handle_registration_result(self, response):
        try:
            result = response.json()
        except ValueError:
            response.failure("Registration response was not JSON")
            return
        if response.status_code == 409 and result.get("code") == "SECTION_FULL":
            response.request_meta["name"] = "register for section (full)"
            response.success()
        elif response.status_code == 200 and result.get("status") == "CONFIRMED" and "id" in result:
            self.registration_id = result["id"]
        else:
            response.failure("Registration response did not report a supported outcome")
