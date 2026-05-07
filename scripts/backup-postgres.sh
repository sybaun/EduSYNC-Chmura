#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p backups
TS=$(date +%Y%m%d-%H%M%S)
source .env
docker compose --env-file .env -f docker-compose.aws.yml exec -T db pg_dump -U "$POSTGRES_USER" "$POSTGRES_DB" > "backups/edusync-${TS}.sql"
echo "Backup saved to backups/edusync-${TS}.sql"
