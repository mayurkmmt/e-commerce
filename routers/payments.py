import razorpay
import os
import hmac
import hashlib

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from datetime import datetime, timezone
from dotenv import load_dotenv

from database import get_db
from models import Payment, Order, User
from schema import PaymentResponse
from routers.auth import get_current_user

load_dotenv()

router = APIRouter(prefix="/payments", tags=["payments"])

razorpay_client = razorpay.Client(
    auth=(os.getenv("RAZORPAY_KEY_ID"), os.getenv("RAZORPAY_KEY_SECRET"))
)


# ── Step 1: Initiate Payment ──────────────────────────────
@router.post("/create/{order_id}")
def create_payment(
    order_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    # Fetch order
    order = db.query(Order).filter(Order.id == order_id).first()
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")

    # Make sure it belongs to current user
    if order.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized")

    # Check payment isn't already done
    payment = db.query(Payment).filter(Payment.order_id == order_id).first()
    if payment and payment.status == "paid":
        raise HTTPException(status_code=400, detail="Order already paid")

    # Create Razorpay order
    razorpay_order = razorpay_client.order.create(
        {
            "amount": int(order.total_price * 100),  # Razorpay needs paise
            "currency": "INR",
            "receipt": f"order_{order_id}",
            "payment_capture": 1,  # auto capture payment
        }
    )

    return {
        "razorpay_order_id": razorpay_order["id"],
        "amount": order.total_price,
        "currency": "INR",
        "key_id": os.getenv("RAZORPAY_KEY_ID"),  # frontend needs this
    }


# ── Step 2: Verify Payment After Success ─────────────────
@router.post("/verify/{order_id}", response_model=PaymentResponse)
def verify_payment(
    order_id: int,
    razorpay_order_id: str,
    razorpay_payment_id: str,
    razorpay_signature: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    # 1. Verify signature — proves payment is genuine
    message = f"{razorpay_order_id}|{razorpay_payment_id}"
    generated_signature = hmac.new(
        os.getenv("RAZORPAY_KEY_SECRET").encode(), message.encode(), hashlib.sha256
    ).hexdigest()

    if generated_signature != razorpay_signature:
        raise HTTPException(status_code=400, detail="Invalid payment signature")

    # 2. Update payment record
    payment = db.query(Payment).filter(Payment.order_id == order_id).first()
    if not payment:
        raise HTTPException(status_code=404, detail="Payment not found")

    payment.status = "paid"
    payment.transaction_id = razorpay_payment_id
    payment.payment_date = datetime.now(timezone.utc)

    # 3. Update order status
    order = db.query(Order).filter(Order.id == order_id).first()
    order.status = "confirmed"

    db.commit()
    db.refresh(payment)
    return payment


# Add a test endpoint temporarily in payments.py
@router.get("/test/payments/{razorpay_order_id}")
def get_payments_for_order(razorpay_order_id: str):
    payments = razorpay_client.order.payments(razorpay_order_id)
    return payments


# Add another test endpoint
@router.get("/test/signature")
def generate_test_signature(razorpay_order_id: str, razorpay_payment_id: str):
    message = f"{razorpay_order_id}|{razorpay_payment_id}"
    signature = hmac.new(
        os.getenv("RAZORPAY_KEY_SECRET").encode(),
        message.encode(),
        hashlib.sha256
    ).hexdigest()
    return {"signature": signature}