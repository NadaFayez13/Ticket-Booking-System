#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
COMPOSE_FILE="$SCRIPT_DIR/docker-compose.yaml"
SCHEMA_FILE="$REPO_ROOT/database/schema.sql"

docker compose -f "$COMPOSE_FILE" up -d node1 node2 node3 haproxy

initialized=false
for _ in $(seq 1 30); do
    if docker exec node1 ./cockroach init --insecure --host=node1 >/dev/null 2>&1; then
        initialized=true
        break
    fi
    if docker exec node1 ./cockroach node status --insecure --host=node1 >/dev/null 2>&1; then
        initialized=true
        break
    fi
    sleep 2
done

if [[ "$initialized" != true ]]; then
    echo "CockroachDB did not initialize" >&2
    exit 1
fi

docker exec -i node1 ./cockroach sql --insecure --host=node1 < "$SCHEMA_FILE"
docker compose -f "$COMPOSE_FILE" up -d --build api

echo "Ready: API http://localhost:8000, CockroachDB via HAProxy localhost:26257"
