import os

os.environ["DATABASE_URL"] = "sqlite:///:memory:"

import pytest
from app import app, db


@pytest.fixture
def client():
    app.config["TESTING"] = True
    with app.app_context():
        db.create_all()
        yield app.test_client()
        db.session.remove()
        db.drop_all()


def test_health(client):
    res = client.get("/api/health")
    assert res.status_code == 200
    assert res.get_json()["status"] == "ok"


def test_register_and_create_workout(client):
    reg = client.post(
        "/api/auth/register",
        json={"username": "warren", "email": "warren@example.com", "password": "secret123"},
    )
    assert reg.status_code == 201
    token = reg.get_json()["token"]
    headers = {"Authorization": f"Bearer {token}"}

    created = client.post(
        "/api/workouts",
        headers=headers,
        json={
            "title": "Push Day",
            "exercises": [{"name": "Bench Press", "sets": 4, "reps": 8, "weight": 60}],
        },
    )
    assert created.status_code == 201
    assert created.get_json()["title"] == "Push Day"

    listed = client.get("/api/workouts", headers=headers)
    assert listed.status_code == 200
    assert len(listed.get_json()) == 1
