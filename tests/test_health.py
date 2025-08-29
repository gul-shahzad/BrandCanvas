from fastapi.testclient import TestClient

from backend.main import app

client = TestClient(app)


def test_root():
    response = client.get("/")
    assert response.status_code == 200
    assert response.json() == {"message": "Welcome to Brand Aligner API"}


def test_health_check():
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    assert "timestamp" in data
    assert data["service"] == "Brand Aligner API"


def test_hello_world():
    response = client.get("/api/v1/health/hello")
    assert response.status_code == 200
    assert response.json() == {
        "message": "Hello, World! This is the Brand Aligner API."
    }
