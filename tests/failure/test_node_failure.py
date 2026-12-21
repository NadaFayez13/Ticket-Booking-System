import json
import queue
import subprocess
import threading
import time
from pathlib import Path
from collections import Counter
from uuid import uuid4

import requests
import psycopg


API_URL = "http://localhost:8000"

DATABASE_URL = (
    "postgresql://root@localhost:26257/"
    "cinema_booking?sslmode=disable&connect_timeout=5"
)

fixture = json.loads(
    Path("results/load/fixture.json").read_text(
        encoding="utf-8"
    )
)

results = []
timeline = []
seats = queue.Queue()
stop_event = threading.Event()

phase = "baseline"
started_at = time.perf_counter()

# Use seats not used by the previous load test.
for seat in fixture["seat_ids"][100:]:
    seats.put(seat)


def mark_phase(name):
    global phase

    phase = name

    event = {
        "phase": name,
        "elapsed_seconds": round(
            time.perf_counter() - started_at, 3
        )
    }

    timeline.append(event)
    print(event, flush=True)


def docker_command(*args):
    result = subprocess.run(
        ["docker", *args],
        capture_output=True,
        text=True,
        check=True,
        timeout=40
    )

    print(result.stdout.strip(), flush=True)


def booking_worker(worker_id):

    session = requests.Session()

    try:
        while not stop_event.is_set():

            try:
                seat_id = seats.get_nowait()
            except queue.Empty:
                return

            request_phase = phase
            key = str(uuid4())

            payload = {
                "customer_id": fixture["customer_ids"][worker_id],
                "showtime_id": fixture["showtime_id"],
                "seat_ids": [seat_id],
                "idempotency_key": key
            }

            start = time.perf_counter()

            record = {
                "worker": worker_id,
                "phase": request_phase,
                "idempotency_key": key,
                "seat_id": seat_id,
                "booking_id": None
            }

            try:
                response = session.post(
                    f"{API_URL}/bookings",
                    json=payload,
                    timeout=60
                )

                record["status"] = response.status_code

                if response.status_code == 201:
                    record["booking_id"] = response.json()[
                        "booking_id"
                    ]
                else:
                    record["error"] = response.text

            except Exception as error:
                record["status"] = 0
                record["error"] = str(error)

            record["latency_ms"] = round(
                (time.perf_counter() - start) * 1000,
                2
            )

            results.append(record)

            print(
                f"{request_phase:16} "
                f"HTTP {record['status']} "
                f"{record['latency_ms']} ms",
                flush=True
            )

            stop_event.wait(1)

    finally:
        session.close()


def main():
    workers = [
        threading.Thread(
            target=booking_worker,
            args=(i,)
        )
        for i in range(2)
    ]

    node_killed = False

    try:
        mark_phase("baseline")

        for worker in workers:
            worker.start()

        time.sleep(10)

        mark_phase("failure_transition")

        print("Stopping node2 abruptly...")
        docker_command("kill", "node2")
        node_killed = True

        mark_phase("degraded")
        time.sleep(20)

        mark_phase("recovery")

        print("Restarting node2...")
        docker_command("start", "node2")
        node_killed = False

        time.sleep(15)

    finally:
        stop_event.set()

        if node_killed:
            docker_command("start", "node2")

        for worker in workers:
            worker.join()

    counts = Counter(
        (r["phase"], r["status"])
        for r in results
    )

    successful = [
        r for r in results
        if r["status"] == 201
    ]

    confirmed_during_failure = counts[("degraded", 201)]

    keys = [
        r["idempotency_key"]
        for r in results
    ]

    with psycopg.connect(DATABASE_URL) as conn:

        stored = conn.execute(
            """
            SELECT idempotency_key, booking_id
            FROM bookings
            WHERE idempotency_key = ANY(%s::UUID[])
            """,
            (keys,)
        ).fetchall()

    stored_map = {
        str(key): str(booking_id)
        for key, booking_id in stored
    }

    integrity_ok = all(
        stored_map.get(r["idempotency_key"])
        == r["booking_id"]
        for r in successful
    )

    unexpected_errors = len(results) - len(successful)

    summary = {
        "total_requests": len(results),
        "successful_requests": len(successful),
        "unexpected_errors": unexpected_errors,
        "failure_rate_percent": round(
            unexpected_errors / max(len(results), 1) * 100,
            2
        ),
        "successful_during_node_failure": confirmed_during_failure,
        "successful_during_recovery": counts[("recovery", 201)],
        "database_records": len(stored),
        "database_integrity_passed": integrity_ok,
        "phases": {
            f"{p}:HTTP_{status}": count
            for (p, status), count in counts.items()
        },
        "availability_and_integrity_passed": (
            counts[("baseline", 201)] > 0
            and confirmed_during_failure > 0
            and counts[("recovery", 201)] > 0
            and integrity_ok
        )
    }

    output = Path("results/failure")
    output.mkdir(parents=True, exist_ok=True)

    (output / "requests.json").write_text(
        json.dumps(results, indent=2),
        encoding="utf-8"
    )

    (output / "timeline.json").write_text(
        json.dumps(timeline, indent=2),
        encoding="utf-8"
    )

    (output / "summary.json").write_text(
        json.dumps(summary, indent=2),
        encoding="utf-8"
    )

    print("\nFAILOVER TEST SUMMARY")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()