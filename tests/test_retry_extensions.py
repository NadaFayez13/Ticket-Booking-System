import unittest
from unittest.mock import patch, MagicMock

from psycopg import errors
from fastapi import HTTPException

from app.database import run_with_retry
from app.read_retry import run_read


class RetryExtensionsTests(unittest.TestCase):

    def test_retry_exhaustion(self):
        with patch(
            "app.database.get_connection",
            side_effect=errors.SerializationFailure("40001")
        ) as connect, patch(
            "app.database.time.sleep"
        ) as sleep:

            with self.assertRaises(errors.SerializationFailure):
                run_with_retry(lambda conn, arg: None, None)

        self.assertEqual(connect.call_count, 5)
        self.assertEqual(sleep.call_count, 4)

    def test_non_retryable_error(self):
        with patch(
            "app.database.get_connection",
            side_effect=errors.UniqueViolation("Duplicate key")
        ) as connect, patch(
            "app.database.time.sleep"
        ) as sleep:

            with self.assertRaises(errors.UniqueViolation):
                run_with_retry(lambda conn, arg: None, None)

        self.assertEqual(connect.call_count, 1)
        sleep.assert_not_called()

    def test_exponential_backoff(self):
        with patch(
            "app.database.get_connection",
            side_effect=errors.SerializationFailure("40001")
        ), patch(
            "app.database.time.sleep"
        ) as sleep:

            with self.assertRaises(errors.SerializationFailure):
                run_with_retry(lambda conn, arg: None, None)

        delays = [
            call.args[0]
            for call in sleep.call_args_list
        ]

        self.assertEqual(delays, [0.1, 0.2, 0.4, 0.8])

    def test_retry_logging(self):
        connection = MagicMock()
        connection.__enter__.return_value = connection

        with patch(
            "app.database.get_connection",
            side_effect=[
                errors.SerializationFailure("40001"),
                connection
            ]
        ), patch(
            "app.database.time.sleep"
        ), self.assertLogs(
            "uvicorn.error", level="INFO"
        ) as logs:

            result = run_with_retry(
                lambda conn, arg: "success",
                None
            )

        self.assertEqual(result, "success")

        output = "\n".join(logs.output)

        self.assertIn("event=db_retry ", output)
        self.assertIn("reason=serialization", output)
        self.assertIn("event=db_retry_success", output)

    def test_read_retry_success(self):
        connection = MagicMock()
        connection.__enter__.return_value = connection

        with patch(
            "app.database.get_connection",
            side_effect=[
                errors.OperationalError("Disconnected"),
                connection
            ]
        ), patch("app.database.time.sleep"):

            result = run_read(
                lambda conn, arg: {"status": "ok"}
            )

        self.assertEqual(result, {"status": "ok"})

    def test_read_retry_exhaustion_returns_503(self):
        with patch(
            "app.read_retry.run_with_retry",
            side_effect=errors.OperationalError(
                "Database unavailable"
            )
        ):
            with self.assertRaises(HTTPException) as context:
                run_read(lambda conn, arg: None)

        self.assertEqual(
            context.exception.status_code,
            503
        )


if __name__ == "__main__":
    unittest.main()