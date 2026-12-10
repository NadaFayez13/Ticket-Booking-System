#!/usr/bin/env bash
set -e

echo "Starting CockroachDB 3-node cluster..."
docker compose up -d

echo "Waiting for nodes to come up..."
sleep 5

echo "Initializing cluster..."
docker exec -it node1 ./cockroach init --insecure --host=node1 || true

echo "Applying schema..."
sed 's/ON DELETE SET NULL/ON DELETE NO ACTION/g' /mnt/c/Users/NadaF/Downloads/schema.sql | docker exec -i node1 ./cockroach sql --insecure --host=node1

echo "Seeding database..."
docker exec -i node1 ./cockroach sql --insecure --host=node1 < /mnt/c/Users/NadaF/Downloads/seed.sql

echo "Checking cluster status..."
docker exec -it node1 ./cockroach node status --insecure --host=node1