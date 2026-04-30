from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from datetime import datetime, timezone

from database import get_db
from models import Order, OrderItem, Item, Payment, User
from schema import OrderCreate, OrderResponse
from routers.auth import get_current_user


router = APIRouter(prefix="/orders", tags=["orders"])


@router.post("/", response_model=OrderResponse)
def create_order(order_data: OrderCreate, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    # 1. Validate all items exist and calculate total
    total_price = 0.0
    order_items_data = []

    for order_item in order_data.items:
        item = db.query(Item).filter(Item.id == order_item.item_id).first()
        if not item:
            raise HTTPException(status_code=404, detail=f"Item {order_item.item_id} not found")

        item_total = item.price * order_item.quantity
        total_price += item_total
        order_items_data.append({
            "item_id": item.id,
            "quantity": order_item.quantity,
            "price_at_order": item.price
        })

    # 2. Create Order
    new_order = Order(
        user_id=current_user.id,  # hardcoded for now, will replace with JWT current user
        order_date=datetime.now(timezone.utc),
        status="pending",
        total_price=total_price
    )
    db.add(new_order)
    db.flush()  # get new_order.id without committing

    # 3. Create OrderItems
    for item_data in order_items_data:
        order_item = OrderItem(
            order_id=new_order.id,
            **item_data
        )
        db.add(order_item)

    # 4. Create Payment record
    payment = Payment(
        order_id=new_order.id,
        amount=total_price,
        status="pending"
    )
    db.add(payment)

    # 5. Commit everything in one transaction
    db.commit()
    db.refresh(new_order)
    return new_order


@router.get("/me", response_model=list[OrderResponse])
def get_my_orders(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    # will replace user_id=1 with JWT current user later
    orders = db.query(Order).filter(Order.user_id == current_user.id).all()
    return orders


@router.get("/{order_id}", response_model=OrderResponse)
def get_order(order_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    order = db.query(Order).filter(Order.id == order_id, Order.user_id == current_user.id).first()
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    return order