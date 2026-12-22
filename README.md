# Ticket Booking System

A cinema ticket booking API built with FastAPI and CockroachDB. Customers can browse movies and showtimes, check seats, create bookings and cancel existing bookings. HAProxy distributes database connections across a three-node CockroachDB cluster.

## Features

- Browse movies and their showtimes.
- View seats and filter by availability.
- Book multiple seats in a transaction and retrieve or cancel a booking.
- Use an idempotency key to repeat a booking request without creating another booking.
- Retry transient database transaction and connection failures.

## Technology

Python 3.12, FastAPI, Uvicorn, Psycopg, CockroachDB, HAProxy and Docker Compose.

## Getting started

Install Docker with Docker Compose and start the Docker engine. From the repository root, run the setup script.

**PowerShell**

```powershell
powershell -ExecutionPolicy Bypass -File .\docker\setup-cluster.ps1
```

**Bash / WSL**

```bash
bash docker/cluster-setup.sh
```

The script starts the three database nodes and HAProxy, initializes the cluster, applies the schema and builds the API container.

| Service | Address |
| --- | --- |
| API | http://localhost:8000 |
| Interactive API docs | http://localhost:8000/docs |
| Health check | http://localhost:8000/health |
| CockroachDB dashboards | http://localhost:8080, http://localhost:8081, http://localhost:8082 |
| SQL through HAProxy | localhost:26257 |

### Sample data

The setup scripts apply the schema only. To populate a fresh database with sample customers, movies, halls, seats and showtimes, run the seed file once.

```powershell
Get-Content -Raw .\database\seed.sql | docker exec -i node1 ./cockroach sql --insecure --host=node1
```

```bash
docker exec -i node1 ./cockroach sql --insecure --host=node1 < database/seed.sql
```

The seed inserts fixed IDs. Running it again against the same populated database can cause duplicate-key errors.

## API endpoints

| Method | Path | Description |
| --- | --- | --- |
| GET | /health | Check API and database access |
| GET | /events | List movies |
| GET | /events/{movie_id}/showtimes | List showtimes for a movie |
| GET | /showtimes/{showtime_id}/seats | List seats for a showtime |
| POST | /bookings | Create a booking |
| GET | /bookings/{booking_id} | Retrieve a booking |
| DELETE | /bookings/{booking_id} | Cancel a booking |

Add `?available_only=true` to the seats endpoint to show available seats only.

### Create a booking

After loading the sample data, send a POST request to `/bookings` with a JSON body such as the following. Check seat availability first.

```json
{
  "customer_id": "11111111-1111-1111-1111-000000000001",
  "showtime_id": "55555555-5555-5555-5555-000000000001",
  "seat_ids": ["44444444-4444-4444-4444-000000000001"],
  "idempotency_key": "a5ee9788-13c1-4a48-91df-fc02d8e75a10"
}
```

Generate a new UUID for each new booking. When retrying the same request, reuse its key and booking details. Reusing a key for different details returns HTTP 409. A successful creation returns HTTP 201.

## Tests

Install Python dependencies in a virtual environment.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt -r requirements-test.txt
.\.venv\Scripts\python.exe -m unittest discover -s tests -p "test_*.py"
```

The repository also includes scripts for concurrent booking, load and node-failure tests under `tests/`. These require a running cluster and appropriate test data. The failure test stops a database node, so run it on the local test cluster.

## Project layout

- `app/` — API routes, booking logic and database access
- `database/` — schema, sample data and database diagrams
- `docker/` — Compose configuration and setup scripts
- `haproxy/` — database proxy configuration
- `tests/` — unit and integration test scripts
- `results/` — recorded test results and screenshots

## Stop the local stack

```powershell
docker compose -f docker/docker-compose.yaml down
```

Named volumes retain database data between starts.
