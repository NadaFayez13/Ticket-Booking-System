# Ticket Booking System

## Transaction handling and failover

The booking endpoint retries CockroachDB serialization failures (`40001`) up to
five times with exponential backoff (100 ms, 200 ms, 400 ms, 800 ms; capped at
2 seconds). Psycopg connection errors are retried through HAProxy so another
healthy database node can accept the connection. Non-retryable database errors
are returned immediately; exhausted retries become HTTP 503 responses.

Each booking request must include a UUID `idempotency_key` in its JSON body.
Clients must reuse the same key and same booking details when retrying a
request. The unique constraint on `bookings.idempotency_key`, requested seat
IDs, and saved response prevent duplicate bookings and let the API return the
original response. Reusing a key for different details returns HTTP 409.

Example:

```json
{
  "customer_id": "11111111-1111-1111-1111-111111111111",
  "showtime_id": "22222222-2222-2222-2222-222222222222",
  "seat_ids": ["33333333-3333-3333-3333-333333333333"],
  "idempotency_key": "44444444-4444-4444-4444-444444444444"
}
```

## Start the API, three-node cluster, and HAProxy

From the repository root in PowerShell:

```powershell
powershell -ExecutionPolicy Bypass -File .\docker\setup-cluster.ps1
```

The setup script starts the three CockroachDB nodes and HAProxy, initializes
the cluster only when needed, applies `database/schema.sql`, then builds and
starts the API container. It can be run again safely.

The API is available at `http://localhost:8000`; SQL connections go through
HAProxy at `localhost:26257`. CockroachDB is pinned to v23.1.30 in Compose.

HAProxy checks each node's SQL TCP port every two seconds and removes a node
after three failed checks. It redispatches new connections among the remaining
healthy nodes.

To inspect proxy and node state:

```powershell
docker logs cinema-haproxy
docker exec node1 ./cockroach node status --insecure --host=node1
```

The same setup is available for Bash/WSL with `bash docker/cluster-setup.sh`.
