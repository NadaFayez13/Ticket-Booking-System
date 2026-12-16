from fastapi import FastAPI
from app.database import get_connection

app = FastAPI(title="Cinema Booking API")


@app.get("/health")
def health():
    with get_connection() as conn:
        row = conn.execute("SELECT count(*) AS movies FROM movies").fetchone()
    return {"status": "ok", "movies": row["movies"]}
