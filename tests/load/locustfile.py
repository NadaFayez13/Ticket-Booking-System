import json
import random
import time
from collections import deque, defaultdict
from pathlib import Path
from uuid import uuid4

import gevent
from locust import HttpUser, task, between, events
from locust.exception import StopUser


fixture = json.loads(
    Path("results/load/fixture.json").read_text(
        encoding="utf-8"
    )
)

requests_queue = deque()
booking_ids_by_key = defaultdict(set)

completed = 0
successful = 0
failed = 0
started_at = 0.0
total_requests = 150


@events.test_start.add_listener
def prepare_requests(environment, **kwargs):
    global completed, successful, failed, started_at

    completed = 0
    successful = 0
    failed = 0

    requests_queue.clear()
    booking_ids_by_key.clear()

    original_requests = []

    for i in range(100):
        original_requests.append({
            "customer_id": fixture["customer_ids"][i],
            "showtime_id": fixture["showtime_id"],
            "seat_ids": [fixture["seat_ids"][i]],
            "idempotency_key": str(uuid4())
        })

    all_requests = (
        original_requests
        + [dict(payload) for payload in original_requests[:50]]
    )

    random.Random(42).shuffle(all_requests)

    requests_queue.extend(all_requests)
    started_at = time.perf_counter()


class BookingUser(HttpUser):

    wait_time = between(0, 0)

    @task
    def create_booking(self):
        global completed, successful, failed

        if not requests_queue:
            raise StopUser()

        payload = requests_queue.popleft()

        with self.client.post(
            "/bookings",
            json=payload,
            catch_response=True,
            name="POST /bookings",
            timeout=60
        ) as response:

            if response.status_code == 201:
                try:
                    data = response.json()
                    booking_id = data["booking_id"]

                    if data["status"] != "confirmed":
                        raise ValueError("Unexpected booking status")

                    booking_ids_by_key[
                        payload["idempotency_key"]
                    ].add(booking_id)

                    successful += 1
                    response.success()

                except Exception as error:
                    failed += 1
                    response.failure(str(error))

            else:
                failed += 1
                response.failure(
                    f"HTTP {response.status_code}: "
                    f"{response.text[:150]}"
                )

        completed += 1

        if completed == total_requests:
            gevent.spawn_later(
                0.2,
                self.environment.runner.quit
            )


@events.test_stop.add_listener
def save_results(environment, **kwargs):

    elapsed = max(
        time.perf_counter() - started_at,
        0.001
    )

    unique_booking_ids = {
        booking_id
        for ids in booking_ids_by_key.values()
        for booking_id in ids
    }

    mismatched_keys = sum(
        len(ids) > 1
        for ids in booking_ids_by_key.values()
    )

    stats = environment.stats.total

    passed = (
        completed == 150
        and successful == 150
        and failed == 0
        and len(unique_booking_ids) == 100
        and mismatched_keys == 0
    )

    summary = {
        "total_requests": completed,
        "successful_http_requests": successful,
        "failed_http_requests": failed,
        "unique_booking_ids": len(unique_booking_ids),
        "idempotency_mismatches": mismatched_keys,
        "duration_seconds": round(elapsed, 3),
        "requests_per_second": round(completed / elapsed, 2),
        "average_latency_ms": round(stats.avg_response_time, 2),
        "p95_latency_ms": stats.get_response_time_percentile(0.95),
        "p99_latency_ms": stats.get_response_time_percentile(0.99),
        "failure_rate_percent": round(
            failed / completed * 100, 2
        ) if completed else None,
        "passed": passed
    }

    Path("results/load/summary.json").write_text(
        json.dumps(summary, indent=2),
        encoding="utf-8"
    )

    print("\nFINAL LOAD TEST SUMMARY")
    print(json.dumps(summary, indent=2))

    if not passed:
        environment.process_exit_code = 1