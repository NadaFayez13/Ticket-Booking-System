import json
import threading
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from urllib.request import Request, urlopen
from urllib.error import HTTPError
from uuid import uuid4


API_URL = "http://localhost:8000"
TOTAL_REQUESTS = 20

CUSTOMER_ID = "11111111-1111-1111-1111-000000000001"
SHOWTIME_ID = "55555555-5555-5555-5555-000000000001"
SEAT_ID = "44444444-4444-4444-4444-000000000005"

barrier = threading.Barrier(TOTAL_REQUESTS)


def book_seat(request_id):
    payload = {
        "customer_id": CUSTOMER_ID,
        "showtime_id": SHOWTIME_ID,
        "seat_ids": [SEAT_ID],
        "idempotency_key": str(uuid4())
    }

    request = Request(
        url=f"{API_URL}/bookings",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST"
    )

    barrier.wait(timeout=30)

    start = time.perf_counter()

    try:
        with urlopen(request, timeout=60) as response:
            status = response.status
            detail = response.read().decode("utf-8")

    except HTTPError as error:
        status = error.code
        detail = error.read().decode("utf-8")

    except Exception as error:
        status = 0
        detail = str(error)

    latency_ms = (time.perf_counter() - start) * 1000

    return {
        "request_id": request_id,
        "status": status,
        "latency_ms": latency_ms,
        "detail": detail
    }


def main():
    print(f"Sending {TOTAL_REQUESTS} concurrent requests...")

    with ThreadPoolExecutor(
        max_workers=TOTAL_REQUESTS
    ) as executor:
        results = list(
            executor.map(book_seat, range(TOTAL_REQUESTS))
        )

    counts = Counter(result["status"] for result in results)

    successful = counts[201]
    conflicts = counts[409]
    unexpected = TOTAL_REQUESTS - successful - conflicts

    print("\nREQUEST RESULTS")
    print("-" * 55)

    for result in results:
        print(
            f"Request {result['request_id']:02d} | "
            f"HTTP {result['status']} | "
            f"{result['latency_ms']:.2f} ms"
        )

        if result["status"] not in (201, 409):
            print("  Error:", result["detail"])

    print("\nSUMMARY")
    print("-" * 55)

    print(f"Total requests:      {TOTAL_REQUESTS}")
    print(f"Successful bookings: {successful}")
    print(f"Booking conflicts:   {conflicts}")
    print(f"Unexpected errors:   {unexpected}")

    avg_latency = sum(
        r["latency_ms"] for r in results
    ) / TOTAL_REQUESTS

    print(f"Average latency:     {avg_latency:.2f} ms")

    passed = (
        successful == 1
        and conflicts == TOTAL_REQUESTS - 1
        and unexpected == 0
    )

    print(f"Test result: {'PASS' if passed else 'FAIL'}")


if __name__ == "__main__":
    main()