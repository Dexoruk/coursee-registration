"""Prepare one synthetic account per Locust user before taking measurements."""
import argparse
import concurrent.futures
import json
import os
from urllib.error import HTTPError
from urllib.request import Request, urlopen


def prepare_user(base_url, prefix, password, number):
    email = f"{prefix}-{number}@example.invalid"
    body = json.dumps({"email": email, "name": f"Load Student {number}", "password": password}).encode()
    request = Request(f"{base_url}/api/auth/register", data=body,
                      headers={"Content-Type": "application/json"})
    try:
        with urlopen(request, timeout=45):
            return
    except HTTPError as error:
        if error.code == 400 and json.load(error).get("error") == "Email already exists":
            return
        raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("url")
    parser.add_argument("count", type=int)
    args = parser.parse_args()
    prefix = os.environ.get("LOCUST_STUDENT_PREFIX", "load")
    password = os.environ["LOCUST_STUDENT_PASSWORD"]
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as executor:
        for _ in executor.map(
            lambda number: prepare_user(args.url.rstrip("/"), prefix, password, number),
            range(1, args.count + 1),
        ):
            pass
    print(f"Prepared {args.count} synthetic students for prefix {prefix!r}.")


if __name__ == "__main__":
    main()
