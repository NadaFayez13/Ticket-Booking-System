CREATE DATABASE IF NOT EXISTS cinema_booking;
USE cinema_booking;

-- 1. Customers
CREATE TABLE IF NOT EXISTS customers (
    customer_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    full_name STRING NOT NULL,
    email STRING UNIQUE NOT NULL,
    created_at TIMESTAMPTZ DEFAULT now()
);

-- 2. Movies
CREATE TABLE IF NOT EXISTS movies (
    movie_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    title STRING NOT NULL,
    duration_minutes INT NOT NULL CHECK (duration_minutes > 0),
    genre STRING
);

-- 3. Halls
CREATE TABLE IF NOT EXISTS halls (
    hall_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    hall_name STRING UNIQUE NOT NULL,
    capacity INT NOT NULL CHECK (capacity > 0)
);

-- 4. Seats
CREATE TABLE IF NOT EXISTS seats (
    seat_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    hall_id UUID NOT NULL REFERENCES halls(hall_id) ON DELETE CASCADE,
    row_label STRING NOT NULL,
    seat_number INT NOT NULL,
    UNIQUE (hall_id, row_label, seat_number)
);

-- 5. Showtimes
CREATE TABLE IF NOT EXISTS showtimes (
    showtime_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    movie_id UUID NOT NULL REFERENCES movies(movie_id) ON DELETE CASCADE,
    hall_id UUID NOT NULL REFERENCES halls(hall_id) ON DELETE CASCADE,
    start_time TIMESTAMPTZ NOT NULL,
    ticket_price DECIMAL(10, 2) NOT NULL CHECK (ticket_price >= 0),
    INDEX idx_showtimes_movie_time (movie_id, start_time)
);

-- 6. Bookings
CREATE TABLE IF NOT EXISTS bookings (
    booking_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    customer_id UUID NOT NULL REFERENCES customers(customer_id),
    showtime_id UUID NOT NULL REFERENCES showtimes(showtime_id),
    idempotency_key UUID UNIQUE NOT NULL,
    request_seat_ids UUID[] NOT NULL,
    idempotency_response JSONB,
    status STRING NOT NULL DEFAULT 'pending'
        CHECK (status IN ('pending', 'confirmed', 'cancelled', 'failed')),
    total_amount DECIMAL(10, 2) NOT NULL CHECK (total_amount >= 0),
    created_at TIMESTAMPTZ DEFAULT now(),
    CONSTRAINT uq_bookings_booking_showtime UNIQUE (booking_id, showtime_id),
    INDEX idx_bookings_customer (customer_id)
);

-- Keep existing local databases compatible when this task is applied later.
ALTER TABLE bookings ADD COLUMN IF NOT EXISTS request_seat_ids UUID[];
ALTER TABLE bookings ADD COLUMN IF NOT EXISTS idempotency_response JSONB;

-- 7. Showtime_Seats
CREATE TABLE IF NOT EXISTS showtime_seats (
    showtime_id UUID NOT NULL REFERENCES showtimes(showtime_id) ON DELETE CASCADE,
    seat_id UUID NOT NULL REFERENCES seats(seat_id) ON DELETE CASCADE,
    seat_status STRING NOT NULL DEFAULT 'available'
        CHECK (seat_status IN ('available', 'reserved', 'booked')),
    booking_id UUID NULL,
    reserved_until TIMESTAMPTZ NULL,
    PRIMARY KEY (showtime_id, seat_id),
    CONSTRAINT fk_showtime_seats_booking_showtime
        FOREIGN KEY (booking_id, showtime_id)
        REFERENCES bookings (booking_id, showtime_id)
        ON DELETE NO ACTION,
    INDEX idx_showtime_seats_booking (booking_id)
);

-- 8. Tickets
CREATE TABLE IF NOT EXISTS tickets (
    ticket_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    booking_id UUID NOT NULL,
    showtime_id UUID NOT NULL,
    seat_id UUID NOT NULL,
    CONSTRAINT fk_tickets_booking_showtime
        FOREIGN KEY (booking_id, showtime_id)
        REFERENCES bookings (booking_id, showtime_id)
        ON DELETE CASCADE,
    CONSTRAINT fk_tickets_showtime_seat
        FOREIGN KEY (showtime_id, seat_id)
        REFERENCES showtime_seats (showtime_id, seat_id),
    CONSTRAINT uq_tickets_showtime_seat UNIQUE (showtime_id, seat_id)
);
