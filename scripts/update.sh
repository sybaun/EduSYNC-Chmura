#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
./scripts/backup-postgres.sh || true
docker compose --env-file .env -f docker-compose.aws.yml build --no-cache
docker compose --env-file .env -f docker-compose.aws.yml up -d
docker image prune -f
