from uuid import UUID

from fastapi import APIRouter, HTTPException

from app.read_retry import run_read


router = APIRouter(prefix="/events", tags=["events"])


def fetch_movies(conn, argument):
    return conn.execute(
        """
        SELECT movie_id, title, duration_minutes, genre
        FROM movies
        ORDER BY title
        """
    ).fetchall()


def fetch_showtimes(conn, movie_id):
    movie = conn.execute(
        "SELECT movie_id FROM movies WHERE movie_id = %s",
        (movie_id,)
    ).fetchone()

    if movie is None:
        raise HTTPException(
            status_code=404,
            detail="Movie not found"
        )

    return conn.execute(
        """
        SELECT s.showtime_id, h.hall_name,
               s.start_time, s.ticket_price
        FROM showtimes AS s
        JOIN halls AS h ON h.hall_id = s.hall_id
        WHERE s.movie_id = %s
        ORDER BY s.start_time
        """,
        (movie_id,)
    ).fetchall()


@router.get("")
def list_movies():
    return run_read(fetch_movies)


@router.get("/{movie_id}/showtimes")
def list_showtimes(movie_id: UUID):
    return run_read(fetch_showtimes, movie_id)