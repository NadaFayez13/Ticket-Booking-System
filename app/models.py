from uuid import UUID

from pydantic import BaseModel, Field


class BookingCreate(BaseModel):
    customer_id: UUID
    showtime_id: UUID
    seat_ids: list[UUID] = Field(min_length=1)
    # The client must reuse this key when retrying the same HTTP request.
    idempotency_key: UUID
