# EduSync — deployment na AWS EC2

Ta wersja jest przygotowana do uruchomienia na jednej instancji AWS EC2 przez Docker Compose.
Frontend działa publicznie na porcie `80`, a backendowe mikroserwisy i PostgreSQL są dostępne tylko wewnątrz sieci Dockera.

## Architektura na EC2

```text
Internet → EC2:80 → frontend Nginx
                    ├─ statyczny React
                    ├─ /api/*     → gateway → auth/course/task/comm services
                    └─ /uploads/* → gateway → course-service

Docker network:
frontend → gateway → auth-service
                  → course-service
                  → task-service
                  → comm-service
services → db PostgreSQL
```

## 1. Minimalna instancja EC2

Rekomendowane minimum dla demo:

- AMI: Amazon Linux 2023
- Type: `t3.small` albo `t3.medium`
- Disk: 20–30 GB gp3
- Security Group inbound:
  - SSH `22` tylko z Twojego IP
  - HTTP `80` z `0.0.0.0/0`
  - HTTPS `443` opcjonalnie, jeśli dodasz certyfikat

Nie otwieraj publicznie portów `5432`, `8000` ani portów mikroserwisów.

## 2. Instalacja Dockera na EC2

Połącz się z EC2:

```bash
ssh -i key.pem ec2-user@EC2_PUBLIC_IP
```

Zainstaluj Docker:

```bash
sudo yum update -y
sudo yum install -y docker git unzip
sudo systemctl enable docker
sudo systemctl start docker
sudo usermod -aG docker ec2-user
```

Wyloguj się i zaloguj ponownie, potem sprawdź:

```bash
docker info
docker compose version
```

Jeżeli `docker compose` nie działa, doinstaluj plugin zgodnie z dokumentacją Dockera.

## 3. Wgranie projektu na EC2

Z lokalnego komputera:

```powershell
scp -i .\key.pem -r .\edusync ec2-user@EC2_PUBLIC_IP:/home/ec2-user/edusync
```

Albo spakuj katalog i wyślij zipem.

## 4. Konfiguracja środowiska

Na EC2:

```bash
cd /home/ec2-user/edusync
./scripts/generate-env.sh
```

To utworzy `.env` z losowym hasłem PostgreSQL i `SECRET_KEY`.

Możesz też ręcznie zrobić:

```bash
cp .env.aws.example .env
nano .env
```

## 5. Start aplikacji

```bash
cd /home/ec2-user/edusync
./scripts/deploy-ec2.sh
```

Sprawdzenie:

```bash
docker compose --env-file .env -f docker-compose.aws.yml ps
curl -I http://localhost/health
```

W przeglądarce:

```text
http://EC2_PUBLIC_IP
```

## 6. Loginy demo

```text
teacher@edusync.edu / password123
student@edusync.edu / password123
admin@edusync.edu / password123
```

## 7. Logi

```bash
./scripts/logs.sh
```

Albo dla konkretnej usługi:

```bash
docker compose --env-file .env -f docker-compose.aws.yml logs -f task-service
```

## 8. Backup bazy

```bash
./scripts/backup-postgres.sh
```

Backup zapisze się w katalogu `backups/`.

## 9. Aktualizacja aplikacji

Po wgraniu nowych plików:

```bash
./scripts/update.sh
```

## 10. Autostart po restarcie EC2

Kontenery mają `restart: unless-stopped`, więc Docker zwykle sam je podnosi po restarcie. Jeśli chcesz dodatkowy systemd unit:

```bash
sudo cp deploy/systemd/edusync.service /etc/systemd/system/edusync.service
sudo systemctl daemon-reload
sudo systemctl enable edusync
sudo systemctl start edusync
```

Jeżeli projekt jest w innym katalogu niż `/home/ec2-user/edusync`, popraw `WorkingDirectory` w `deploy/systemd/edusync.service`.

## 11. HTTPS

Najprostsze demo działa na HTTP/80. Do realnego publicznego wdrożenia dodaj domenę i HTTPS, np. przez Caddy, Traefik albo Nginx + Certbot. Po dodaniu HTTPS zostaw w Security Group porty `80` i `443`, a porty aplikacyjne nadal trzymaj zamknięte.
