import unittest
from unittest.mock import patch
from uuid import uuid4

import psycopg
from fastapi import HTTPException

from app.database import run_with_retry
from app.models import BookingCreate
from app.routes import bookings
from app.services import booking_service


class FakeConnection:
    def __init__(self):
        self.exit_error = None

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, traceback):
        self.exit_error = exc_type
        return False


class TransactionHandlingTests(unittest.TestCase):
    def test_serialization_retry_uses_new_connection_and_rolls_back_failed_attempt(self):
        connections = [FakeConnection(), FakeConnection()]
        attempts = 0

        def operation(conn, argument):
            nonlocal attempts
            attempts += 1
            if attempts == 1:
                raise psycopg.errors.SerializationFailure("simulated 40001")
            return "ok"

        with patch("app.database.get_connection", side_effect=connections), patch(
            "app.database.time.sleep"
        ):
            self.assertEqual(run_with_retry(operation, None), "ok")

        self.assertEqual(attempts, 2)
        self.assertIsNot(connections[0], connections[1])
        self.assertIsNotNone(connections[0].exit_error)
        self.assertIsNone(connections[1].exit_error)

    def test_operational_error_reconnects_and_retries(self):
        connection = FakeConnection()
        calls = 0

        def connect():
            nonlocal calls
            calls += 1
            if calls == 1:
                raise psycopg.OperationalError("simulated node disconnect")
            return connection

        with patch("app.database.get_connection", side_effect=connect), patch(
            "app.database.time.sleep"
        ):
            self.assertEqual(run_with_retry(lambda conn, arg: "ok", None), "ok")

        self.assertEqual(calls, 2)

    def test_operational_error_maps_to_http_503(self):
        with patch(
            "app.routes.bookings.run_with_retry",
            side_effect=psycopg.OperationalError("simulated node disconnect"),
        ):
            with self.assertRaises(HTTPException) as raised:
                bookings.run_in_transaction(lambda conn, arg: None, None)

        self.assertEqual(raised.exception.status_code, 503)

    def test_duplicate_idempotency_key_returns_saved_result_without_insert(self):
        customer_id, showtime_id, seat_id, key, booking_id = [uuid4() for _ in range(5)]
        response = {
            "booking_id": str(booking_id),
            "status": "confirmed",
            "total_amount": 25,
        }

        class Cursor:
            def fetchone(self):
                return {
                    "booking_id": booking_id,
                    "customer_id": customer_id,
                    "showtime_id": showtime_id,
                    "request_seat_ids": [seat_id],
                    "idempotency_response": response,
                }

        class Connection:
            def __init__(self):
                self.statements = []

            def execute(self, statement, params):
                self.statements.append(statement)
                return Cursor()

        data = BookingCreate(
            customer_id=customer_id,
            showtime_id=showtime_id,
            seat_ids=[seat_id],
            idempotency_key=key,
        )
        conn = Connection()
        self.assertEqual(booking_service.create_booking(conn, data), response)
        self.assertEqual(len(conn.statements), 1)
        self.assertNotIn("INSERT INTO bookings", conn.statements[0])


if __name__ == "__main__":
    unittest.main()
