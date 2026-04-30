# tests/test_payments.py
import pytest
import hmac
import hashlib
from unittest.mock import patch
from fastapi.testclient import TestClient

# ── Auth fixture ──────────────────────────────────────────
@pytest.fixture
def auth_token(client):
    client.post("/auth/register", json={
        "username": "paymenttestuser",
        "email": "paymenttest@example.com",
        "password": "test123"
    })
    response = client.post("/auth/login", data={
        "username": "paymenttestuser",
        "password": "test123"
    })
    return response.json()["access_token"]


# ── Helper: create a full order (payments need an order + payment record) ──
@pytest.fixture
def sample_order(client, auth_token):
    # Create item
    item = client.post("/items/", data={
        "name": "Test Item",
        "price": 100.0,
    }, headers={"Authorization": f"Bearer {auth_token}"}).json()

    # Create order (this also creates a pending payment record)
    order = client.post("/orders/", json={
        "items": [{"item_id": item["id"], "quantity": 1}]
    }, headers={"Authorization": f"Bearer {auth_token}"}).json()

    return order


# ── Helper: generate valid HMAC signature ─────────────────
def generate_signature(razorpay_order_id: str, razorpay_payment_id: str, secret: str = "test_secret"):
    message = f"{razorpay_order_id}|{razorpay_payment_id}"
    return hmac.new(
        secret.encode(),
        message.encode(),
        hashlib.sha256
    ).hexdigest()


# ── 1. Happy Path ─────────────────────────────────────────

def test_create_payment_success(client, auth_token, sample_order):
    # Mock razorpay_client.order.create → return fake razorpay order
    with patch("routers.payments.razorpay_client") as mock_client:
        mock_client.order.create.return_value = {"id": "order_test123"}

        response = client.post(
            f"/payments/create/{sample_order['id']}",
            headers={"Authorization": f"Bearer {auth_token}"}
        )

    assert response.status_code == 200
    data = response.json()
    assert data["razorpay_order_id"] == "order_test123"
    assert data["amount"] == 100.0
    assert data["currency"] == "INR"


def test_verify_payment_success(client, auth_token, sample_order):
    razorpay_order_id = "order_test123"
    razorpay_payment_id = "pay_test123"

    # Generate valid signature using test secret
    valid_signature = generate_signature(razorpay_order_id, razorpay_payment_id)

    with patch("routers.payments.os.getenv", return_value="test_secret"):
        response = client.post(
            f"/payments/verify/{sample_order['id']}",
            params={
                "razorpay_order_id": razorpay_order_id,
                "razorpay_payment_id": razorpay_payment_id,
                "razorpay_signature": valid_signature
            },
            headers={"Authorization": f"Bearer {auth_token}"}
        )

    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "paid"
    assert data["transaction_id"] == razorpay_payment_id


# ── 2. Auth & Security ────────────────────────────────────

def test_create_payment_unauthenticated(client, sample_order):
    response = client.post(f"/payments/create/{sample_order['id']}")
    assert response.status_code == 401


def test_create_payment_another_users_order(client, sample_order):
    # Register and login as user2
    client.post("/auth/register", json={
        "username": "user2",
        "email": "user2@example.com",
        "password": "test123"
    })
    user2_token = client.post("/auth/login", data={
        "username": "user2",
        "password": "test123"
    }).json()["access_token"]

    with patch("routers.payments.razorpay_client") as mock_client:
        mock_client.order.create.return_value = {"id": "order_test123"}

        response = client.post(
            f"/payments/create/{sample_order['id']}",
            headers={"Authorization": f"Bearer {user2_token}"}  # user2 tries user1's order
        )

    assert response.status_code == 403
    assert response.json()["detail"] == "Not authorized"


# ── 3. Edge Cases ─────────────────────────────────────────

def test_create_payment_order_not_found(client, auth_token):
    with patch("routers.payments.razorpay_client"):
        response = client.post(
            "/payments/create/99999",
            headers={"Authorization": f"Bearer {auth_token}"}
        )
    assert response.status_code == 404
    assert response.json()["detail"] == "Order not found"


def test_create_payment_already_paid(client, auth_token, sample_order):
    razorpay_order_id = "order_test123"
    razorpay_payment_id = "pay_test123"
    valid_signature = generate_signature(razorpay_order_id, razorpay_payment_id)

    # First verify → marks as paid
    with patch("routers.payments.os.getenv", return_value="test_secret"):
        client.post(
            f"/payments/verify/{sample_order['id']}",
            params={
                "razorpay_order_id": razorpay_order_id,
                "razorpay_payment_id": razorpay_payment_id,
                "razorpay_signature": valid_signature
            },
            headers={"Authorization": f"Bearer {auth_token}"}
        )

    # Try to create payment again → should reject
    with patch("routers.payments.razorpay_client") as mock_client:
        mock_client.order.create.return_value = {"id": "order_test456"}
        response = client.post(
            f"/payments/create/{sample_order['id']}",
            headers={"Authorization": f"Bearer {auth_token}"}
        )

    assert response.status_code == 400
    assert response.json()["detail"] == "Order already paid"


def test_verify_payment_invalid_signature(client, auth_token, sample_order):
    with patch("routers.payments.os.getenv", return_value="test_secret"):
        response = client.post(
            f"/payments/verify/{sample_order['id']}",
            params={
                "razorpay_order_id": "order_test123",
                "razorpay_payment_id": "pay_test123",
                "razorpay_signature": "this_is_a_fake_signature"  # ← wrong
            },
            headers={"Authorization": f"Bearer {auth_token}"}
        )

    assert response.status_code == 400
    assert response.json()["detail"] == "Invalid payment signature"


def test_verify_payment_not_found(client, auth_token, sample_order):
    razorpay_order_id = "order_test123"
    razorpay_payment_id = "pay_test123"
    valid_signature = generate_signature(razorpay_order_id, razorpay_payment_id)

    with patch("routers.payments.os.getenv", return_value="test_secret"):
        response = client.post(
            "/payments/verify/99999",  # non-existent order
            params={
                "razorpay_order_id": razorpay_order_id,
                "razorpay_payment_id": razorpay_payment_id,
                "razorpay_signature": valid_signature
            },
            headers={"Authorization": f"Bearer {auth_token}"}
        )

    assert response.status_code == 404