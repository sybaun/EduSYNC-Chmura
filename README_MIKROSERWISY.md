# EduSync — wersja mikroserwisowa

Ta wersja dzieli poprzedni backend monolityczny FastAPI na kilka usług uruchamianych przez Docker Compose.

## Usługi

- `frontend` — React/Nginx, port `5173`
- `gateway` — Nginx API Gateway, port `8000`
- `auth-service` — logowanie, rejestracja, użytkownicy
- `course-service` — kursy, moduły, materiały, widok kursu, statyczne pliki `/uploads`
- `task-service` — zadania, rozwiązania, oceny
- `comm-service` — wiadomości i powiadomienia
- `db` — PostgreSQL

## Uruchomienie

```powershell
cd "C:\Users\Albert\OneDrive - Office 365\Pulpit\edusync"
docker compose down -v --rmi local
docker compose build --no-cache
docker compose up
```

Aplikacja:

```text
http://localhost:5173
```

API Gateway:

```text
http://localhost:8000/health
```

## Loginy demo

```text
teacher@edusync.edu / password123
student@edusync.edu / password123
admin@edusync.edu / password123
```

## Routing w gateway

- `/api/auth/*`, `/api/users` → `auth-service`
- `/api/courses*`, `/api/modules/*/materials`, `/uploads/*` → `course-service`
- `/api/modules/*/assignments`, `/api/assignments*`, `/api/submissions*`, `/api/grades*` → `task-service`
- `/api/messages*`, `/api/notifications*` → `comm-service`

Uwaga: to jest szybka, edukacyjna wersja mikroserwisowa. Usługi mają własne procesy i kontenery, ale nadal współdzielą jedną bazę PostgreSQL, żeby projekt pozostał prosty do uruchomienia na jednym komputerze.
