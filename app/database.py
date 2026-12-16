import os
import psycopg
from psycopg.rows import dict_row

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql://root@localhost:26257/cinema_booking?sslmode=disable",
)


def get_connection():
    return psycopg.connect(DATABASE_URL, row_factory=dict_row)
