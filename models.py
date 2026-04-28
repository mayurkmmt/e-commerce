from datetime import datetime, timezone

from sqlalchemy.orm import relationship

from database import Base
from sqlalchemy import Column, Integer, String, Float, Boolean
from sqlalchemy import DateTime, ForeignKey


class Item(Base):
    __tablename__ = "items"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False)
    units = Column(Integer, nullable=False, default=500, server_default="500")
    price = Column(Float, nullable=False)
    is_offer = Column(Boolean, default=False)
    photo_url = Column(String, nullable=True)


class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True, index=True)
    username = Column(String, unique=True, nullable=False)
    email = Column(String, unique=True, nullable=False)
    hashed_password = Column(String, nullable=False)
    image_url = Column(String, nullable=True)


class Order(Base):
    __tablename__ = "orders"
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(ForeignKey("users.id"), nullable=False)
    order_date = Column(DateTime, nullable=False, default=datetime.utcnow)  # add default
    status = Column(String, nullable=False, default="pending", server_default="pending")
    total_price = Column(Float, nullable=False)

    items = relationship("OrderItem", back_populates="order") 

class OrderItem(Base):
    __tablename__ = "order_items"
    id = Column(Integer, primary_key=True, index=True)
    order_id = Column(ForeignKey("orders.id"), nullable=False)
    item_id = Column(ForeignKey("items.id"), nullable=False)
    quantity = Column(Integer, nullable=False, default=1, server_default="1")
    price_at_order = Column(Float, nullable=False) 

    order = relationship("Order", back_populates="items")
class Payment(Base):
    __tablename__ = "payments"
    id = Column(Integer, primary_key=True, index=True)
    order_id = Column(ForeignKey("orders.id"), nullable=False, unique=True)
    amount = Column(Float, nullable=False)
    status = Column(String, nullable=False, default="pending", server_default="pending")
    payment_date = Column(DateTime, nullable=True)  # null until payment is made
    transaction_id = Column(String, nullable=True)  # filled by Razorpay webhook