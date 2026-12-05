import argparse
import json
import time
import uuid
from collections import Counter
from urllib.error import HTTPError
from urllib.request import Request, urlopen


VIN = "1HGCM82633A004352"
BASE_URL = "http://127.0.0.1:8000"


def make_payload(source, dealer, order):
    fields = {
        "alpha": {
            "dealer_id": dealer,
            "ro_number": order,
            "vin": VIN,
            "complaint": "Engine rattling",
        },
        "beta": {
            "store_id": dealer,
            "ticket_no": order,
            "vehicle_vin": VIN,
            "customer_complaint": "Engine rattling",
        },
        "gamma": {
            "rooftop": dealer,
            "order": order,
            "vin": VIN,
            "concern": "Engine rattling",
        },
    }
    return fields[source]


def send(source, payload):
    request = Request(
        f"{BASE_URL}/integrations/{source}/repairs",
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    try:
        with urlopen(request, timeout=15) as response:
            return response.status
    except HTTPError as exc:
        return exc.code


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--count", type=int, default=1000)
    parser.add_argument("--dealerships", type=int, default=10)
    args = parser.parse_args()

    if args.count < 20 or args.dealerships < 1:
        parser.error("Use at least 20 records and 1 dealership")

    run_id = uuid.uuid4().hex[:8]
    sources = ["alpha", "beta", "gamma"]

    results = Counter()
    originals = []

    start = time.perf_counter()

    # Phase 1: Create unique repair records.
    for i in range(args.count):
        source = sources[i % len(sources)]
        dealer = f"DEALER-{i % args.dealerships:03d}"
        order = f"{run_id}-RO-{i:06d}"

        payload = make_payload(source, dealer, order)
        originals.append((source, payload))

        status = send(source, payload)
        results[f"create_{status}"] += 1

    # Phase 2: Retry 10% of the original requests.
    retry_count = args.count // 10

    for source, payload in originals[:retry_count]:
        status = send(source, payload)
        results[f"retry_{status}"] += 1

    # Phase 3: Send 20 conflicting updates.
    for source, original in originals[:20]:
        payload = original.copy()

        complaint_field = {
            "alpha": "complaint",
            "beta": "customer_complaint",
            "gamma": "concern",
        }[source]

        payload[complaint_field] = "Different reported issue"

        status = send(source, payload)
        results[f"conflict_{status}"] += 1

    # Phase 4: Send 20 malformed requests.
    for source, original in originals[:20]:
        payload = original.copy()

        vin_field = {
            "alpha": "vin",
            "beta": "vehicle_vin",
            "gamma": "vin",
        }[source]

        payload.pop(vin_field)

        status = send(source, payload)
        results[f"invalid_{status}"] += 1

    elapsed = time.perf_counter() - start
    total = sum(results.values())

    print("\nServiceBay ingestion simulation")
    print("--------------------------------")
    print(f"Run ID:          {run_id}")
    print(f"Dealerships:     {args.dealerships}")
    print(f"Unique records:  {args.count}")
    print(f"Total requests:  {total}")
    print(f"Elapsed seconds: {elapsed:.2f}")
    print(f"Requests/sec:    {total / elapsed:.2f}")

    for label, count in sorted(results.items()):
        print(f"{label}: {count}")

    expected = {
        "create_201": args.count,
        "retry_200": retry_count,
        "conflict_409": 20,
        "invalid_422": 20,
    }

    success = dict(results) == expected

    print("\nResult:", "PASS" if success else "FAIL")

    if not success:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
