import pytest

@pytest.fixture
def auth_token(client):
    # Pehle user register karo
    client.post("/auth/register", json={
        "username": "itemtestuser",
        "email": "itemtest@example.com",
        "password": "test123"
    })
    # Login karke token lo
    response = client.post("/auth/login", data={
        "username": "itemtestuser",
        "password": "test123"
    })
    return response.json()["access_token"]


def test_create_item(client, auth_token):
    response = client.post("/items/", data={
        "name": "Test Item",
        "price": 99.99,
        "is_offer": False
    }, headers={"Authorization": f"Bearer {auth_token}"})
    assert response.status_code == 201
    assert response.json()["name"] == "Test Item"

def test_get_items(client, auth_token):
    response = client.get("/items/", headers={"Authorization": f"Bearer {auth_token}"})
    assert response.status_code == 200
    assert isinstance(response.json(), list)

def test_get_item_not_found(client, auth_token):
    response = client.get("/items/9999", headers={"Authorization": f"Bearer {auth_token}"})
    assert response.status_code == 404

def test_delete_item(client, auth_token):
    # Pehle create karo
    create = client.post("/items/", data={
        "name": "Delete Me",
        "price": 10.0,
    }, headers={"Authorization": f"Bearer {auth_token}"})
    item_id = create.json()["id"]

    # Phir delete karo
    response = client.delete(f"/items/{item_id}", headers={"Authorization": f"Bearer {auth_token}"})
    assert response.status_code == 200