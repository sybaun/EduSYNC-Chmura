#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
if [ ! -f .env ]; then
  echo "No .env found. Generating production secrets..."
  ./scripts/generate-env.sh
fi
docker compose --env-file .env -f docker-compose.aws.yml pull || true
docker compose --env-file .env -f docker-compose.aws.yml build --no-cache
docker compose --env-file .env -f docker-compose.aws.yml up -d
echo ""
echo "Status:"
docker compose --env-file .env -f docker-compose.aws.yml ps
echo ""
echo "Health check: curl -I http://localhost/health"
