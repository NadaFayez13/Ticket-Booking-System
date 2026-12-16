from uuid import UUID

from fastapi import APIRouter, HTTPException

from app.database import get_connection

router = APIRouter(prefix="/showtimes", tags=["seats"])


@router.get("/{showtime_id}/seats")
def list_seats(showtime_id: UUID, available_only: bool = False):
    query = """
        SELECT s.seat_id, s.row_label, s.seat_number, ss.seat_status
        FROM showtime_seats AS ss
        JOIN seats AS s ON s.seat_id = ss.seat_id
        WHERE ss.showtime_id = %s
    """
    if available_only:
        query += " AND ss.seat_status = 'available'"
    query += " ORDER BY s.row_label, s.seat_number"

    with get_connection() as conn:
        showtime = conn.execute(
            "SELECT showtime_id FROM showtimes WHERE showtime_id = %s", (showtime_id,)
        ).fetchone()
        if showtime is None:
            raise HTTPException(status_code=404, detail="Showtime not found")
        return conn.execute(query, (showtime_id,)).fetchall()
