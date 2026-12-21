
import os
import time

import psycopg
from psycopg.rows import dict_row


DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql://root@localhost:26257/cinema_booking?sslmode=disable&connect_timeout=5",
)


def get_connection():
    return psycopg.connect(DATABASE_URL, row_factory=dict_row)


def run_with_retry(operation, argument, max_attempts=5, base_delay=0.1, max_delay=2.0):
    """
    Retry the complete database operation for CockroachDB serialization
    failures (SQLSTATE 40001) and connection failures routed through HAProxy.
    """
    if max_attempts < 1:
        raise ValueError("max_attempts must be at least 1")
    if base_delay < 0 or max_delay < 0:
        raise ValueError("retry delays cannot be negative")

    for attempt in range(max_attempts):
        try:
            with get_connection() as conn:
                return operation(conn, argument)

        except psycopg.Error as error:
            # CockroachDB serialization failures can safely retry the full
            # transaction. Operational errors let psycopg reconnect through
            # HAProxy after a backend node becomes unavailable. Booking writes
            # are protected from duplicate effects by their idempotency key.
            retryable = error.sqlstate == "40001" or isinstance(
                error, psycopg.OperationalError
            )
            if not retryable:
                raise

            # No attempts remain: propagate the database error.
            if attempt == max_attempts - 1:
                raise

            # Exponential backoff: 0.1, 0.2, 0.4, 0.8 seconds...
            delay = min(max_delay, base_delay * (2 ** attempt))
            time.sleep(delay)

    raise RuntimeError("unreachable")
