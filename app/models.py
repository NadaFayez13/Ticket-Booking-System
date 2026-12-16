from uuid import UUID, uuid4

from pydantic import BaseModel, Field


class BookingCreate(BaseModel):
    customer_id: UUID
    showtime_id: UUID
    seat_ids: list[UUID] = Field(min_length=1)
    idempotency_key: UUID = Field(default_factory=uuid4)
