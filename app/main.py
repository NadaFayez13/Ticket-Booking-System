from fastapi import FastAPI

from app.database import get_connection
from app.routes import bookings, events, seats

app = FastAPI(title="Cinema Booking API")
app.include_router(events.router)
app.include_router(seats.router)
app.include_router(bookings.router)


@app.get("/health")
def health():
    with get_connection() as conn:
        row = conn.execute("SELECT count(*) AS movies FROM movies").fetchone()
    return {"status": "ok", "movies": row["movies"]}
