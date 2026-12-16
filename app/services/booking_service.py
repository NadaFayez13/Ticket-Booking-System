class NotFoundError(Exception):
    pass


class ConflictError(Exception):
    pass


def create_booking(conn, data):
    seat_ids = list(dict.fromkeys(data.seat_ids))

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
            (customer_id, showtime_id, idempotency_key, status, total_amount)
        VALUES (%s, %s, %s, 'confirmed', %s)
        RETURNING booking_id, status, total_amount
        """,
        (
            data.customer_id,
            data.showtime_id,
            data.idempotency_key,
            showtime["ticket_price"] * len(seat_ids),
        ),
    ).fetchone()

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

    return booking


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
        raise ConflictError("Booking is already cancelled")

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
