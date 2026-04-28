from pydantic import BaseModel, EmailStr
from datetime import datetime
from typing import Optional


# ───────────────────────────────
# Item Schemas
# ───────────────────────────────
class ItemBase(BaseModel):
    name: str
    units: int
    price: float
    is_offer: bool = False
    photo_url: Optional[str] = None


class ItemCreate(ItemBase):
    pass


class ItemResponse(ItemBase):
    id: int

    class Config:
        from_attributes = True


# ───────────────────────────────
# User Schemas
# ───────────────────────────────
class UserCreate(BaseModel):
    username: str
    email: EmailStr
    password: str
    image_url: Optional[str] = None


class UserResponse(BaseModel):
    id: int
    username: str
    email: str
    image_url: Optional[str] = None

    class Config:
        from_attributes = True


# ───────────────────────────────
# Order Schemas
# ───────────────────────────────
class OrderItemCreate(BaseModel):
    item_id: int
    quantity: int = 1


class OrderItemResponse(BaseModel):
    id: int
    item_id: int
    quantity: int
    price_at_order: float

    class Config:
        from_attributes = True


class OrderCreate(BaseModel):
    items: list[OrderItemCreate]


class OrderResponse(BaseModel):
    id: int
    user_id: int
    order_date: datetime
    status: str
    total_price: float
    items: list[OrderItemResponse] = []

    class Config:
        from_attributes = True


# ───────────────────────────────
# Payment Schemas
# ───────────────────────────────
class PaymentResponse(BaseModel):
    id: int
    order_id: int
    amount: float
    status: str
    payment_date: Optional[datetime] = None
    transaction_id: Optional[str] = None

    class Config:
        from_attributes = True
