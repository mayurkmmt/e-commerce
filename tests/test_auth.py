def test_register_user(client):
    response = client.post("/auth/register", json={
        "username": "testuser",
        "email": "test@example.com",
        "password": "test123"
    })
    assert response.status_code == 201


def test_login_user(client):
    # Register first — each test has a fresh DB
    client.post("/auth/register", json={
        "username": "testuser",
        "email": "test@example.com",
        "password": "test123"
    })

    response = client.post("/auth/login", data={
        "username": "testuser",
        "password": "test123"
    })
    assert response.status_code == 200
    assert "access_token" in response.json()