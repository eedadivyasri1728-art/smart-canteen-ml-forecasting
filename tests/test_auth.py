from conftest import register


def test_register_logs_in_and_me_returns_profile(client):
    response = register(client)
    assert response.status_code == 201
    me = client.get("/api/v1/me").get_json()["data"]
    assert me["email"] == "student@test.local" and me["role"] == "student"


def test_register_rejects_weak_password(client):
    response = client.post("/api/v1/auth/register", json={"name": "Sam", "email": "sam@test.local", "password": "short"})
    assert response.status_code == 400


def test_register_rejects_duplicate_email(client):
    register(client)
    assert register(client).status_code == 409


def test_login_wrong_password_is_unauthenticated(client):
    register(client)
    other = client.application.test_client()
    response = other.post("/api/v1/auth/login", json={"email": "student@test.local", "password": "WrongPass1"})
    assert response.status_code == 401


def test_protected_routes_require_login(client):
    assert client.get("/api/v1/menu").status_code == 401
