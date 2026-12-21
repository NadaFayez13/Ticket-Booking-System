from fastapi import HTTPException
from psycopg import errors

from app.database import run_with_retry


def run_read(operation, argument=None, max_attempts=5):
    try:
        return run_with_retry(
            operation,
            argument,
            max_attempts=max_attempts
        )

    except (errors.OperationalError,
            errors.SerializationFailure) as error:

        raise HTTPException(
            status_code=503,
            detail="Database temporarily unavailable"
        ) from error