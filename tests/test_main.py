from fastapi.testclient import TestClient

from src.api.v1 import API_PREFIX, API_VERSION
from src.main import app


def test_root() -> None:
    response = TestClient(app).get(
        "/", headers={"Authorization": "Bearer api-test-token"}
    )
    assert response.status_code == 200
    assert response.json() == {"message": "Hello R2D2 services"}


def test_root_requires_api_token() -> None:
    assert TestClient(app).get("/").status_code == 401


def test_health() -> None:
    response = TestClient(app).get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_v1_api_routes_keep_their_versioned_prefix() -> None:
    """Protect existing clients from accidental route-prefix changes."""
    paths = set(app.openapi()["paths"])
    assert API_VERSION == "1"
    assert API_PREFIX == "/api/v1"
    assert "/api/v1/spanglish/quiz-options" in paths
    assert "/api/v1/spanglish/quizzes" in paths
    assert "/api/v1/spanglish/artists" in paths
    assert "/api/v1/spanglish/songs" in paths
    assert "/api/v1/spanglish/quizzes/results" in paths
    assert "/api/v1/email/send-email" in paths
    assert "/api/v1/forms/zaansrecht" in paths


def test_application_routes_are_not_exposed_without_a_version() -> None:
    """Require all business endpoints to opt into a public API version."""
    paths = set(app.openapi()["paths"])
    assert "/spanglish/quizzes" not in paths
    assert "/email/send-email" not in paths
    assert "/forms/zaansrecht" not in paths


def test_song_endpoints_require_authentication() -> None:
    """Never expose a user's artist or song collection anonymously."""
    client = TestClient(app)
    assert client.get("/api/v1/spanglish/artists").status_code == 401
    assert client.get("/api/v1/spanglish/songs").status_code == 401


def test_protected_endpoints_advertise_bearer_authentication_in_openapi() -> None:
    schema = app.openapi()
    form_post = schema["paths"]["/api/v1/forms/zaansrecht"]["post"]
    assert form_post["security"]
    assert "reCAPTCHA" in form_post["description"]
    assert "API_TOKEN" in form_post["description"]
    assert schema["paths"]["/api/v1/forms/"]["get"]["security"]
    assert schema["paths"]["/api/v1/email/send-user-email"]["post"]["security"]
    assert schema["paths"]["/api/v1/email/all-emails"]["get"]["security"]
    assert "HTTPBearer" in schema["components"]["securitySchemes"]


def test_health_monitoring_and_auth_entrypoints_remain_public_in_openapi() -> None:
    schema = app.openapi()
    assert "/health" in schema["paths"]
    assert "security" not in schema["paths"]["/health"]["get"]
    assert "/metrics" not in schema["paths"]
    assert "security" not in schema["paths"]["/api/v1/auth/login"]["post"]


def test_direct_calls_without_credentials_are_denied_for_protected_routes() -> None:
    client = TestClient(app)
    assert client.get("/api/v1/forms/").status_code == 401
    assert (
        client.put("/api/v1/forms/1/status", json={"new_status": "NEW"}).status_code
        == 401
    )
    assert client.get("/api/v1/email/all-emails").status_code == 401
