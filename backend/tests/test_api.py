import os
from pathlib import Path

os.environ["DATABASE_URL"] = "sqlite:///./test_edusync.db"
os.environ["SECRET_KEY"] = "test-secret"

from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)


def login(email="student@edusync.edu", password="password123"):
    response = client.post("/api/auth/login", json={"email": email, "password": password})
    assert response.status_code == 200, response.text
    return response.json()["access_token"]


def test_health():
    assert client.get("/health").json()["status"] == "ok"


def test_student_can_read_courses():
    token = login()
    response = client.get("/api/courses", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 200
    assert response.json()[0]["title"] == "Matematyka"


def test_teacher_can_create_course():
    token = login("teacher@edusync.edu")
    response = client.post(
        "/api/courses",
        headers={"Authorization": f"Bearer {token}"},
        json={"title": "Informatyka", "description": "Algorytmy"},
    )
    assert response.status_code == 200
    assert response.json()["title"] == "Informatyka"
