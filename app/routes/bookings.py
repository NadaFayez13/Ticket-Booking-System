
from uuid import UUID

from fastapi import APIRouter, HTTPException
from psycopg import errors

from app.database import run_with_retry
from app.models import BookingCreate
from app.services import booking_service

router = APIRouter(prefix="/bookings", tags=["bookings"])


def run_in_transaction(operation, argument):
    try:
        return run_with_retry(operation, argument)

    except booking_service.NotFoundError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error

    except booking_service.ConflictError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error

    except errors.UniqueViolation as error:
        raise HTTPException(
            status_code=409,
            detail="Duplicate booking request",
        ) from error

    except errors.SerializationFailure as error:
        raise HTTPException(
            status_code=503,
            detail="Transaction could not be completed after retries. Please retry the request.",
        ) from error

    except errors.OperationalError as error:
        raise HTTPException(
            status_code=503,
            detail="Database connection is temporarily unavailable. Please retry the request.",
        ) from error


@router.post("", status_code=201)
def create_booking(data: BookingCreate):
    return run_in_transaction(booking_service.create_booking, data)


@router.get("/{booking_id}")
def get_booking(booking_id: UUID):
    return run_in_transaction(booking_service.get_booking, booking_id)


@router.delete("/{booking_id}")
def cancel_booking(booking_id: UUID):
    return run_in_transaction(booking_service.cancel_booking, booking_id)
