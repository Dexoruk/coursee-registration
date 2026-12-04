"""Locust traffic shape with a quiet period, opening surge, and cooldown."""
import os

from locust import LoadTestShape
from locustfile import Student  # Locust discovers this user class from the module.


class RegistrationOpening(LoadTestShape):
    peak_users = int(os.environ.get("LOCUST_PEAK_USERS", "200"))
    peak_seconds = int(os.environ.get("LOCUST_PEAK_SECONDS", "600"))
    quiet_users = min(10, max(1, peak_users // 5))

    def tick(self):
        elapsed = self.get_run_time()
        if elapsed < 60:
            return self.quiet_users, 5
        if elapsed < 60 + self.peak_seconds:
            return self.peak_users, 30
        if elapsed < 120 + self.peak_seconds:
            return self.quiet_users, 30
        return None
