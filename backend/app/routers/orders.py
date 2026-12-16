from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.database import get_db
from app.entities import Order, OrderItem, Product, User, utc_now
from app.models import OrderCreate, OrderOut
from app.security import get_current_user
from app.services.firebase import publish_order_update

router = APIRouter()


@router.post("", response_model=OrderOut, status_code=status.HTTP_201_CREATED)
def create_order(
    payload: OrderCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if user.role != "customer":
        raise HTTPException(status_code=403, detail="Only customers can place orders")

    quantities: dict[int, int] = {}
    for item in payload.items:
        quantities[item.product_id] = quantities.get(item.product_id, 0) + item.qty

    products: dict[int, Product] = {}
    for product_id in sorted(quantities):
        product = db.scalar(
            select(Product).where(Product.id == product_id, Product.active.is_(True)).with_for_update()
        )
        if product is None:
            raise HTTPException(status_code=404, detail=f"Product {product_id} not found")
        if product.stock_qty < quantities[product_id]:
            raise HTTPException(status_code=400, detail=f"Insufficient stock for {product.brand}")
        if product.price_cents <= 0:
            raise HTTPException(
                status_code=409,
                detail=f"Set a valid price for {product.brand} before accepting orders",
            )
        products[product_id] = product

    total_cents = sum(
        products[product_id].price_cents * quantity
        for product_id, quantity in quantities.items()
    )
    now = utc_now()
    order = Order(
        user_id=user.id,
        total_cents=total_cents,
        payment_mode=payload.payment_mode,
        status="pending",
        delivery_address=payload.delivery_address.strip(),
        promised_at=now + timedelta(minutes=10),
    )
    db.add(order)
    for product_id, quantity in quantities.items():
        product = products[product_id]
        product.stock_qty -= quantity
        order.items.append(
            OrderItem(
                product_id=product_id,
                qty=quantity,
                unit_price_cents=product.price_cents,
            )
        )
    db.commit()
    db.refresh(order)
    publish_order_update(db, order)
    return order


@router.get("", response_model=list[OrderOut])
def list_orders(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if user.role == "worker":
        raise HTTPException(status_code=403, detail="Workers should use the delivery queue")
    query = select(Order).options(selectinload(Order.items)).order_by(Order.created_at.desc())
    if user.role == "customer":
        query = query.where(Order.user_id == user.id)
    return db.scalars(query).all()


@router.get("/{order_id}", response_model=OrderOut)
def get_order(
    order_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    order = db.scalar(
        select(Order).options(selectinload(Order.items)).where(Order.id == order_id)
    )
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found")
    if user.role == "customer" and order.user_id != user.id:
        raise HTTPException(status_code=404, detail="Order not found")
    if user.role == "worker" and order.assigned_to_id != user.id:
        raise HTTPException(status_code=403, detail="Order is not assigned to this worker")
    return order


@router.post("/{order_id}/cancel", response_model=OrderOut)
def cancel_order(
    order_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    order = db.get(Order, order_id)
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found")
    if user.role == "customer":
        if order.user_id != user.id or order.status != "pending":
            raise HTTPException(status_code=403, detail="Only your pending orders can be cancelled")
    elif user.role != "admin":
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    if order.status in {"delivered", "cancelled"}:
        raise HTTPException(status_code=409, detail="Order cannot be cancelled")
    order.status = "cancelled"
    for item in order.items:
        product = db.get(Product, item.product_id)
        if product is not None and product.active:
            product.stock_qty += item.qty
    db.commit()
    db.refresh(order)
    publish_order_update(db, order)
    return order
