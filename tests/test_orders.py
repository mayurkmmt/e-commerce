import pytest

# ── Same auth fixture as test_items.py ───────────────────
@pytest.fixture
def auth_token(client):
    client.post("/auth/register", json={
        "username": "ordertestuser",
        "email": "ordertest@example.com",
        "password": "test123"
    })
    response = client.post("/auth/login", data={
        "username": "ordertestuser",
        "password": "test123"
    })
    return response.json()["access_token"]


# ── Helper to create an item first (orders need items) ───
@pytest.fixture
def sample_item(client, auth_token):
    response = client.post("/items/", data={
        "name": "Test Item",
        "price": 100.0,
    }, headers={"Authorization": f"Bearer {auth_token}"})
    return response.json()


# ── 1. Happy Path ─────────────────────────────────────────
def test_create_order_success(client, auth_token, sample_item):
    response = client.post("/orders/", json={
        "items": [{"item_id": sample_item["id"], "quantity": 2}]
    }, headers={"Authorization": f"Bearer {auth_token}"})

    assert response.status_code == 200
    assert response.json()["status"] == "pending"
    assert response.json()["total_price"] == 200.0  # 100 * 2


def test_get_my_orders(client, auth_token, sample_item):
    # Create an order first
    client.post("/orders/", json={
        "items": [{"item_id": sample_item["id"], "quantity": 1}]
    }, headers={"Authorization": f"Bearer {auth_token}"})

    response = client.get("/orders/me", headers={"Authorization": f"Bearer {auth_token}"})
    assert response.status_code == 200
    assert isinstance(response.json(), list)
    assert len(response.json()) == 1


def test_get_order_by_id(client, auth_token, sample_item):
    # Create an order first
    create_resp = client.post("/orders/", json={
        "items": [{"item_id": sample_item["id"], "quantity": 1}]
    }, headers={"Authorization": f"Bearer {auth_token}"})
    order_id = create_resp.json()["id"]

    response = client.get(f"/orders/{order_id}", headers={"Authorization": f"Bearer {auth_token}"})
    assert response.status_code == 200
    assert response.json()["id"] == order_id


# ── 2. Auth & Security ────────────────────────────────────
def test_create_order_unauthenticated(client, sample_item):
    response = client.post("/orders/", json={
        "items": [{"item_id": sample_item["id"], "quantity": 1}]
    })  # No auth header
    assert response.status_code == 401


def test_get_order_another_users_order(client, sample_item):
    # Register second user
    client.post("/auth/register", json={
        "username": "user2",
        "email": "user2@example.com",
        "password": "test123"
    })
    login = client.post("/auth/login", data={
        "username": "user2",
        "password": "test123"
    })
    user2_token = login.json()["access_token"]

    # user1 creates an order (sample_item was created by user1 via auth_token)
    # But we need auth_token here — get it fresh
    client.post("/auth/register", json={
        "username": "user1",
        "email": "user1@example.com",
        "password": "test123"
    })
    login1 = client.post("/auth/login", data={
        "username": "user1",
        "password": "test123"
    })
    user1_token = login1.json()["access_token"]

    create_resp = client.post("/orders/", json={
        "items": [{"item_id": sample_item["id"], "quantity": 1}]
    }, headers={"Authorization": f"Bearer {user1_token}"})
    order_id = create_resp.json()["id"]

    # user2 tries to access user1's order
    response = client.get(f"/orders/{order_id}", headers={"Authorization": f"Bearer {user2_token}"})
    assert response.status_code == 404  # not theirs → looks like it doesn't exist


# ── 3. Edge Cases ─────────────────────────────────────────
def test_create_order_invalid_item(client, auth_token):
    response = client.post("/orders/", json={
        "items": [{"item_id": 99999, "quantity": 1}]  # doesn't exist
    }, headers={"Authorization": f"Bearer {auth_token}"})
    assert response.status_code == 404


def test_get_order_not_found(client, auth_token):
    response = client.get("/orders/99999", headers={"Authorization": f"Bearer {auth_token}"})
    assert response.status_code == 404


def test_get_my_orders_empty(client, auth_token):
    # Fresh user, no orders yet
    response = client.get("/orders/me", headers={"Authorization": f"Bearer {auth_token}"})
    assert response.status_code == 200
    assert response.json() == []


def test_create_order_multiple_items_correct_total(client, auth_token):
    # Create two items
    item1 = client.post("/items/", data={"name": "Item1", "price": 50.0},
                        headers={"Authorization": f"Bearer {auth_token}"}).json()
    item2 = client.post("/items/", data={"name": "Item2", "price": 150.0},
                        headers={"Authorization": f"Bearer {auth_token}"}).json()

    response = client.post("/orders/", json={
        "items": [
            {"item_id": item1["id"], "quantity": 2},   # 50 * 2 = 100
            {"item_id": item2["id"], "quantity": 1},   # 150 * 1 = 150
        ]
    }, headers={"Authorization": f"Bearer {auth_token}"})

    assert response.status_code == 200
    assert response.json()["total_price"] == 250.0