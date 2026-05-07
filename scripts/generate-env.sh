#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
if [ -f .env ]; then
  echo ".env already exists. Remove it first if you want to regenerate."
  exit 0
fi
DB_PASS=$(openssl rand -hex 18)
SECRET=$(openssl rand -hex 48)
cat > .env <<ENV
POSTGRES_DB=edusync
POSTGRES_USER=edusync
POSTGRES_PASSWORD=${DB_PASS}
SECRET_KEY=${SECRET}
TOKEN_TTL_SECONDS=86400
ENV
chmod 600 .env
echo "Created .env with random secrets."
