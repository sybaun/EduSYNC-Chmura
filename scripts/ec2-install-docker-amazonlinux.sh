#!/usr/bin/env bash
set -euo pipefail
sudo yum update -y
sudo yum install -y docker git unzip
sudo systemctl enable docker
sudo systemctl start docker
sudo usermod -aG docker ec2-user
# Docker Compose plugin is usually included/available through Docker packages on AL2023.
# Verify after reconnect: docker compose version
sudo systemctl status docker --no-pager
cat <<'MSG'

Docker installed. IMPORTANT: log out and SSH back in so group permissions are applied.
Then run: docker info && docker compose version
MSG
