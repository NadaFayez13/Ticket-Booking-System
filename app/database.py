import logging
import os
import time

import psycopg
from psycopg.rows import dict_row


logger = logging.getLogger("uvicorn.error")

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql://root@localhost:26257/cinema_booking"
    "?sslmode=disable&connect_timeout=5",
)


def get_connection():
    return psycopg.connect(
        DATABASE_URL,
        row_factory=dict_row
    )


def run_with_retry(
    operation,
    argument,
    max_attempts=5,
    base_delay=0.1,
    max_delay=2.0
):
    if max_attempts < 1:
        raise ValueError("max_attempts must be at least 1")

    if base_delay < 0 or max_delay < 0:
        raise ValueError("retry delays cannot be negative")

    operation_name = getattr(
        operation,
        "__name__",
        "unknown"
    )

    for attempt in range(max_attempts):
        try:
            with get_connection() as conn:
                result = operation(conn, argument)

            if attempt > 0:
                logger.info(
                    "event=db_retry_success operation=%s retries=%d",
                    operation_name,
                    attempt
                )

            return result

        except psycopg.Error as error:

            if error.sqlstate == "40001":
                reason = "serialization"

            elif isinstance(error, psycopg.OperationalError):
                reason = "connection"

            else:
                raise

            if attempt == max_attempts - 1:
                logger.error(
                    "event=db_retry_exhausted "
                    "operation=%s reason=%s retries=%d",
                    operation_name,
                    reason,
                    attempt
                )
                raise

            delay = min(
                max_delay,
                base_delay * (2 ** attempt)
            )

            logger.warning(
                "event=db_retry operation=%s reason=%s "
                "retry_number=%d delay_ms=%.0f",
                operation_name,
                reason,
                attempt + 1,
                delay * 1000
            )

            time.sleep(delay)

    raise RuntimeError("unreachable")