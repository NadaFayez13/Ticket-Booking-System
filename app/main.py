from fastapi import FastAPI

from app.read_retry import run_read
from app.routes import bookings, events, seats


app = FastAPI(title="Cinema Booking API")

app.include_router(events.router)
app.include_router(seats.router)
app.include_router(bookings.router)


def check_database(conn, argument):
    row = conn.execute(
        "SELECT count(*) AS movies FROM movies"
    ).fetchone()

    return {
        "status": "ok",
        "movies": row["movies"]
    }


@app.get("/health")
def health():
    return run_read(
        check_database,
        max_attempts=2
    )