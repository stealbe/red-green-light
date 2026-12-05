from fastapi.testclient import TestClient

from config import settings
from main import app

client = TestClient(app)


def test_status_code():
    response = client.get("/api/status")

    assert response.status_code == 200


def test_status_response():
    response = client.get("/api/status")
    data = response.json()

    assert data["status"] == "online"
    assert data["name"] == settings.app_name
    assert data["version"] == settings.app_version


def test_openapi():
    response = client.get("/openapi.json")

    assert response.status_code == 200
