from psycopg.errors import SerializationFailure


class NotFoundError(Exception):
    pass


class ConflictError(Exception):
    pass


def create_booking(conn, data):
    seat_ids = list(dict.fromkeys(data.seat_ids))

    # Return the original booking for a repeated request. The unique key and
    # this lookup are in the same transaction as booking/ticket writes.
    existing = conn.execute(
        """
        SELECT booking_id, customer_id, showtime_id, request_seat_ids, idempotency_response
        FROM bookings WHERE idempotency_key = %s
        """,
        (data.idempotency_key,),
    ).fetchone()
    if existing is not None:
        previous_seat_ids = existing["request_seat_ids"]
        if previous_seat_ids is None:  # Rows created before idempotency metadata.
            previous_seat_ids = [
                row["seat_id"]
                for row in conn.execute(
                    "SELECT seat_id FROM tickets WHERE booking_id = %s",
                    (existing["booking_id"],),
                ).fetchall()
            ]
        if (
            existing["customer_id"] != data.customer_id
            or existing["showtime_id"] != data.showtime_id
            or set(previous_seat_ids) != set(seat_ids)
        ):
            raise ConflictError("Idempotency key was already used for a different request")
        # A successful booking stores this response before commit, so retries
        # return the same result even if the booking was later cancelled.
        if existing["idempotency_response"] is not None:
            return existing["idempotency_response"]
        return {
            "booking_id": existing["booking_id"],
            "status": "confirmed",
            "total_amount": conn.execute(
                "SELECT total_amount FROM bookings WHERE booking_id = %s",
                (existing["booking_id"],),
            ).fetchone()["total_amount"],
        }

    customer = conn.execute(
        "SELECT customer_id FROM customers WHERE customer_id = %s",
        (data.customer_id,),
    ).fetchone()
    if customer is None:
        raise NotFoundError("Customer not found")

    showtime = conn.execute(
        "SELECT ticket_price FROM showtimes WHERE showtime_id = %s",
        (data.showtime_id,),
    ).fetchone()
    if showtime is None:
        raise NotFoundError("Showtime not found")

    booking = conn.execute(
        """
        INSERT INTO bookings
            (customer_id, showtime_id, idempotency_key, request_seat_ids, status, total_amount)
        VALUES (%s, %s, %s, %s, 'confirmed', %s)
        ON CONFLICT (idempotency_key) DO NOTHING
        RETURNING booking_id, status, total_amount
        """,
        (
            data.customer_id,
            data.showtime_id,
            data.idempotency_key,
            seat_ids,
            showtime["ticket_price"] * len(seat_ids),
        ),
    ).fetchone()
    if booking is None:
        # A concurrent request with the same key inserted after the lookup.
        # Restart in a fresh transaction so the original row becomes visible.
        raise SerializationFailure("Concurrent idempotency key insert; retry transaction")

    updated = conn.execute(
        """
        UPDATE showtime_seats
        SET seat_status = 'booked', booking_id = %s, reserved_until = NULL
        WHERE showtime_id = %s AND seat_id = ANY(%s) AND seat_status = 'available'
        """,
        (booking["booking_id"], data.showtime_id, seat_ids),
    )
    if updated.rowcount != len(seat_ids):
        raise ConflictError("One or more seats are not available")

    for seat_id in seat_ids:
        conn.execute(
            "INSERT INTO tickets (booking_id, showtime_id, seat_id) VALUES (%s, %s, %s)",
            (booking["booking_id"], data.showtime_id, seat_id),
        )

    return conn.execute(
        """
        UPDATE bookings
        SET idempotency_response = jsonb_build_object(
            'booking_id', booking_id,
            'status', status,
            'total_amount', total_amount
        )
        WHERE booking_id = %s
        RETURNING idempotency_response
        """,
        (booking["booking_id"],),
    ).fetchone()["idempotency_response"]


def get_booking(conn, booking_id):
    booking = conn.execute(
        """
        SELECT booking_id, customer_id, showtime_id, status, total_amount, created_at
        FROM bookings WHERE booking_id = %s
        """,
        (booking_id,),
    ).fetchone()
    if booking is None:
        raise NotFoundError("Booking not found")

    booking["seats"] = conn.execute(
        """
        SELECT s.seat_id, s.row_label, s.seat_number
        FROM tickets AS t
        JOIN seats AS s ON s.seat_id = t.seat_id
        WHERE t.booking_id = %s
        ORDER BY s.row_label, s.seat_number
        """,
        (booking_id,),
    ).fetchall()
    return booking


def cancel_booking(conn, booking_id):
    booking = conn.execute(
        "SELECT status FROM bookings WHERE booking_id = %s FOR UPDATE",
        (booking_id,),
    ).fetchone()
    if booking is None:
        raise NotFoundError("Booking not found")
    if booking["status"] == "cancelled":
        return {"booking_id": booking_id, "status": "cancelled"}

    conn.execute("DELETE FROM tickets WHERE booking_id = %s", (booking_id,))
    conn.execute(
        """
        UPDATE showtime_seats
        SET seat_status = 'available', booking_id = NULL, reserved_until = NULL
        WHERE booking_id = %s
        """,
        (booking_id,),
    )
    conn.execute(
        "UPDATE bookings SET status = 'cancelled' WHERE booking_id = %s",
        (booking_id,),
    )
    return {"booking_id": booking_id, "status": "cancelled"}
