"""Verify ServiceBay's local demo environment."""

import argparse
import json
import sys
from urllib.error import HTTPError, URLError
from urllib.request import urlopen


def fetch(base_url, path):
    try:
        with urlopen(f"{base_url}{path}", timeout=10) as response:
            return json.load(response)
    except (HTTPError, URLError, TimeoutError, ValueError) as exc:
        raise RuntimeError(f"{path}: {exc}") from exc


def check(condition, description):
    print(f"{'PASS' if condition else 'FAIL'}  {description}")
    return bool(condition)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--url", default="http://127.0.0.1:8000"
    )
    parser.add_argument(
        "--audio-id",
        help="Optional ID of a completed audio recording",
    )
    args = parser.parse_args()

    base = args.url.rstrip("/")
    passed = []

    try:
        health = fetch(base, "/health")
        passed.append(check(
            health.get("status") == "ok",
            "FastAPI health check",
        ))

        overview = fetch(base, "/monitoring/overview")
        passed.append(check(
            isinstance(overview.get("total_repairs"), int)
            and overview["total_repairs"] >= 0,
            "Repair metrics available",
        ))

        passed.append(check(
            isinstance(overview.get("transcription_status"), dict),
            "Transcription metrics available",
        ))

        dealerships = fetch(base, "/monitoring/dealerships")
        passed.append(check(
            isinstance(dealerships, list),
            "Dealership activity available",
        ))

        repairs = fetch(base, "/monitoring/repairs")
        passed.append(check(
            isinstance(repairs, list),
            "Recent repairs available",
        ))

        failures = fetch(base, "/monitoring/failures")
        passed.append(check(
            isinstance(failures, list),
            "Failure monitoring available",
        ))

        if args.audio_id:
            audio = fetch(
                base,
                f"/audio/{args.audio_id}/transcription",
            )

            passed.append(check(
                audio.get("status") == "completed"
                and bool(audio.get("transcript")),
                "Completed audio transcription available",
            ))

        print()
        print(f"Checks passed: {sum(passed)}/{len(passed)}")

        if not all(passed):
            sys.exit(1)

        print("ServiceBay demo verification: PASS")

    except RuntimeError as exc:
        print(f"ServiceBay demo verification: FAIL - {exc}")
        sys.exit(1)


if __name__ == "__main__":
    main()
