import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import uuid4

import psycopg


DATABASE_URL = (
    "postgresql://root@localhost:26257/"
    "cinema_booking?sslmode=disable"
)

TOTAL_CUSTOMERS = 100
TOTAL_SEATS = 300


def main():
    run_id = uuid4()

    movie_id = uuid4()
    hall_id = uuid4()
    showtime_id = uuid4()

    customer_ids = [
        uuid4() for _ in range(TOTAL_CUSTOMERS)
    ]

    seat_ids = [
        uuid4() for _ in range(TOTAL_SEATS)
    ]

    with psycopg.connect(DATABASE_URL) as conn:

        conn.execute(
            """
            INSERT INTO movies
                (movie_id, title, duration_minutes, genre)
            VALUES (%s, %s, %s, %s)
            """,
            (
                movie_id,
                f"Performance Test {run_id}",
                120,
                "Test"
            )
        )

        conn.execute(
            """
            INSERT INTO halls
                (hall_id, hall_name, capacity)
            VALUES (%s, %s, %s)
            """,
            (
                hall_id,
                f"Test Hall {run_id}",
                TOTAL_SEATS
            )
        )

        conn.execute(
            """
            INSERT INTO showtimes
                (showtime_id, movie_id, hall_id,
                 start_time, ticket_price)
            VALUES (%s, %s, %s, %s, %s)
            """,
            (
                showtime_id,
                movie_id,
                hall_id,
                datetime.now(timezone.utc) + timedelta(days=1),
                100
            )
        )

        with conn.cursor() as cursor:

            cursor.executemany(
                """
                INSERT INTO customers
                    (customer_id, full_name, email)
                VALUES (%s, %s, %s)
                """,
                [
                    (
                        customer_id,
                        f"Test Customer {i}",
                        f"{customer_id}@test.invalid"
                    )
                    for i, customer_id in enumerate(customer_ids)
                ]
            )

            cursor.executemany(
                """
                INSERT INTO seats
                    (seat_id, hall_id, row_label, seat_number)
                VALUES (%s, %s, %s, %s)
                """,
                [
                    (
                        seat_id,
                        hall_id,
                        chr(65 + i // 20),
                        i % 20 + 1
                    )
                    for i, seat_id in enumerate(seat_ids)
                ]
            )

            cursor.executemany(
                """
                INSERT INTO showtime_seats
                    (showtime_id, seat_id, seat_status)
                VALUES (%s, %s, 'available')
                """,
                [
                    (showtime_id, seat_id)
                    for seat_id in seat_ids
                ]
            )

    fixture = {
        "run_id": str(run_id),
        "movie_id": str(movie_id),
        "hall_id": str(hall_id),
        "showtime_id": str(showtime_id),
        "customer_ids": list(map(str, customer_ids)),
        "seat_ids": list(map(str, seat_ids))
    }

    output = Path("results/load/fixture.json")
    output.parent.mkdir(parents=True, exist_ok=True)

    output.write_text(
        json.dumps(fixture, indent=2),
        encoding="utf-8"
    )

    print("Test data created successfully")
    print(f"Run ID: {run_id}")
    print(f"Showtime ID: {showtime_id}")
    print(f"Customers: {TOTAL_CUSTOMERS}")
    print(f"Available seats: {TOTAL_SEATS}")
    print(f"Fixture saved: {output}")


if __name__ == "__main__":
    main()