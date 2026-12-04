"""Provision synthetic opening-test accounts before starting the Locust workers."""

import argparse
import os
from concurrent.futures import ThreadPoolExecutor
import requests


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("host")
    parser.add_argument("--count", type=int, required=True)
    args = parser.parse_args()
    prefix = os.environ["FIXTURE_PREFIX"]
    password = os.environ["FIXTURE_PASSWORD"]
    if not 1 <= args.count <= 10000:
        parser.error("Choose 1 to 10000 accounts.")

    def create(index):
        response = requests.post(
            args.host.rstrip("/") + "/api/auth/register",
            timeout=30,
            json={
                "email": f"{prefix}{index}@opening.invalid",
                "name": f"Test Student {index}",
                "password": password,
            },
        )
        if response.status_code not in (200, 201):
            raise RuntimeError(
                f"Account {index}: HTTP {response.status_code}; use a fresh fixture prefix."
            )

    with ThreadPoolExecutor(max_workers=6) as pool:
        for _ in pool.map(create, range(args.count)):
            pass
    print(f"Created {args.count} synthetic students.")


if __name__ == "__main__":
    main()
