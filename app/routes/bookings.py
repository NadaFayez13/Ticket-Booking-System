from uuid import UUID

from fastapi import APIRouter, HTTPException
from psycopg import errors

from app.database import get_connection
from app.models import BookingCreate
from app.services import booking_service

router = APIRouter(prefix="/bookings", tags=["bookings"])


def run_in_transaction(operation, argument):
    try:
        with get_connection() as conn:
            return operation(conn, argument)
    except booking_service.NotFoundError as error:
        raise HTTPException(status_code=404, detail=str(error))
    except booking_service.ConflictError as error:
        raise HTTPException(status_code=409, detail=str(error))
    except errors.UniqueViolation:
        raise HTTPException(status_code=409, detail="Duplicate booking request")


@router.post("", status_code=201)
def create_booking(data: BookingCreate):
    return run_in_transaction(booking_service.create_booking, data)


@router.get("/{booking_id}")
def get_booking(booking_id: UUID):
    return run_in_transaction(booking_service.get_booking, booking_id)


@router.delete("/{booking_id}")
def cancel_booking(booking_id: UUID):
    return run_in_transaction(booking_service.cancel_booking, booking_id)
