# EduSync — LMS Platform

Fullstack платформа: React (Vite) + FastAPI + SQLite (dev) / PostgreSQL (prod).

---

## 🚀 Быстрый запуск (Docker Compose — рекомендуется)

```bash
# 1. Клонируй / распакуй проект
cd edusync

# 2. Запусти всё одной командой
docker compose up --build
```

После старта:
- **Фронтенд**: http://localhost:5173
- **API (Swagger)**: http://localhost:8000/docs
- **PostgreSQL**: localhost:5432

---

## 💻 Локальный запуск без Docker

### Backend (FastAPI + SQLite)

```bash
cd edusync/backend

# Установи зависимости
pip install -r requirements.txt

# Запусти (SQLite автоматически, PostgreSQL не нужен)
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

### Frontend (React + Vite)

```bash
cd edusync

# Установи зависимости
npm install

# Запусти dev-сервер
npm run dev
```

Открой: http://localhost:5173

---

## 🔑 Демо-аккаунты

| Email                    | Пароль      | Роль         |
|--------------------------|-------------|--------------|
| student@edusync.edu      | password123 | Студент      |
| teacher@edusync.edu      | password123 | Преподаватель |
| admin@edusync.edu        | password123 | Администратор|

---

## ✅ Что реализовано

- **Логин/Выход** — JWT авторизация, корректное переключение между профилями
- **Роли** — student / teacher / admin (разные UI и вкладки)
- **Курсы** — список, просмотр модулей и материалов
- **Задания** — студент отправляет решение; преподаватель видит работы и выставляет оценки
- **Оценки** — реальные данные из API (`/api/grades/me`)
- **Сообщения** — отправка новых, просмотр входящих/исходящих, **ответ на сообщение** (Reply)
- **Уведомления** — реальные из БД
- **Материалы** — добавление преподавателем через UI

---

## 🏗 Структура проекта

```
edusync/
├── src/
│   ├── App.jsx          # Весь фронтенд (React)
│   └── main.jsx
├── backend/
│   └── app/
│       ├── main.py      # FastAPI endpoints
│       ├── schema.sql   # Схема БД
│       ├── schemas.py   # Pydantic модели
│       ├── database.py  # SQLite / PostgreSQL
│       └── security.py  # JWT + bcrypt
├── docker-compose.yml
├── Dockerfile.frontend
└── package.json
```

---

## 🔧 Переменные окружения

**Backend** (`.env` или переменные среды):
```
DATABASE_URL=sqlite:///./edusync.db   # или postgresql://user:pass@host/db
SECRET_KEY=your-secret-key
```

**Frontend** (`.env` или аргумент сборки):
```
VITE_API_URL=http://localhost:8000
```

## AWS EC2 deployment

This package includes an EC2-ready deployment profile:

```bash
./scripts/generate-env.sh
./scripts/deploy-ec2.sh
```

See `README_AWS_EC2.md` for the full AWS EC2 deployment guide.
