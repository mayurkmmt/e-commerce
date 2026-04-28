import pytest

@pytest.fixture
def auth_token(client):
    client.post("/auth/register", json={
        "username": "usertestuser",
        "email": "usertest@example.com",
        "password": "test123"
    })
    response = client.post("/auth/login", data={
        "username": "usertestuser",
        "password": "test123"
    })
    return response.json()["access_token"]


def test_get_me(client, auth_token):
    response = client.get("/users/me", headers={"Authorization": f"Bearer {auth_token}"})
    assert response.status_code == 200
    assert response.json()["username"] == "usertestuser"

def test_get_me_unauthorized(client):
    response = client.get("/users/me")
    assert response.status_code == 401