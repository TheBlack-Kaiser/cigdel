import csv
import io
from collections import defaultdict
from datetime import datetime, timezone
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.database import get_db
from app.entities import Order, User
from app.models import OrderOut, Role, UserOut, WorkerAssignment, WorkerCreate, WorkerUpdate
from app.security import require_roles
from app.services.firebase import publish_order_update

router = APIRouter()


@router.get("/users", response_model=list[UserOut])
def list_users(
    role: Role = "customer",
    _: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    return db.scalars(select(User).where(User.role == role).order_by(User.created_at.desc())).all()


@router.get("/workers")
def list_workers(
    _: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    workers = db.scalars(select(User).where(User.role == "worker").order_by(User.name)).all()
    result = []
    for worker in workers:
        completed = db.scalar(
            select(func.count(Order.id)).where(
                Order.assigned_to_id == worker.id,
                Order.status == "delivered",
            )
        )
        earnings = db.scalar(
            select(func.coalesce(func.sum(Order.worker_earning_cents), 0)).where(
                Order.assigned_to_id == worker.id,
                Order.status == "delivered",
            )
        )
        result.append(
            {
                "id": worker.id,
                "phone": worker.phone,
                "name": worker.name,
                "active": worker.active,
                "completed_deliveries": completed or 0,
                "earnings_cents": earnings or 0,
            }
        )
    return result


@router.post("/workers")
def create_worker(
    payload: WorkerCreate,
    _: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    worker = db.scalar(select(User).where(User.phone == payload.phone))
    if worker is None:
        worker = User(phone=payload.phone, name=payload.name, role="worker")
        db.add(worker)
    elif worker.role == "admin":
        raise HTTPException(status_code=409, detail="An admin account cannot be changed to a worker")
    else:
        worker.role = "worker"
        worker.name = payload.name
        worker.active = True
    db.commit()
    db.refresh(worker)
    return {
        "id": worker.id,
        "phone": worker.phone,
        "name": worker.name,
        "role": worker.role,
        "active": worker.active,
    }


@router.patch("/workers/{worker_id}")
def update_worker(
    worker_id: int,
    payload: WorkerUpdate,
    _: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    worker = db.get(User, worker_id)
    if worker is None or worker.role != "worker":
        raise HTTPException(status_code=404, detail="Worker not found")
    worker.active = payload.active
    db.commit()
    return {"id": worker.id, "active": worker.active}


@router.get("/orders", response_model=list[OrderOut])
def list_all_orders(
    status: str | None = None,
    _: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    query = select(Order).options(selectinload(Order.items)).order_by(Order.created_at.desc())
    if status:
        query = query.where(Order.status == status)
    return db.scalars(query).all()


@router.post("/orders/{order_id}/assign", response_model=OrderOut)
def assign_order(
    order_id: int,
    payload: WorkerAssignment,
    _: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    order = db.scalar(select(Order).where(Order.id == order_id).with_for_update())
    worker = db.get(User, payload.worker_id)
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found")
    if worker is None or worker.role != "worker" or not worker.active:
        raise HTTPException(status_code=404, detail="Active worker not found")
    if order.status not in {"pending", "paid"}:
        raise HTTPException(status_code=409, detail="Only queued orders can be assigned")
    order.assigned_to_id = worker.id
    db.commit()
    db.refresh(order)
    publish_order_update(db, order)
    return order


@router.post("/orders/{order_id}/auto-assign", response_model=OrderOut)
def auto_assign_order(
    order_id: int,
    _: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    order = db.scalar(select(Order).where(Order.id == order_id).with_for_update())
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found")
    if order.status not in {"pending", "paid"}:
        raise HTTPException(status_code=409, detail="Only queued orders can be assigned")
    active_work = (
        select(Order.assigned_to_id, func.count(Order.id).label("active_count"))
        .where(Order.status.in_(("preparing", "out_for_delivery")))
        .group_by(Order.assigned_to_id)
        .subquery()
    )
    worker = db.scalar(
        select(User)
        .outerjoin(active_work, User.id == active_work.c.assigned_to_id)
        .where(User.role == "worker", User.active.is_(True))
        .order_by(func.coalesce(active_work.c.active_count, 0), User.id)
    )
    if worker is None:
        raise HTTPException(status_code=409, detail="No active workers are available")
    order.assigned_to_id = worker.id
    db.commit()
    db.refresh(order)
    publish_order_update(db, order)
    return order


def _sales_rows(db: Session):
    earned = (
        ((Order.payment_mode == "upi") & (Order.status.in_(("paid", "preparing", "out_for_delivery", "delivered"))))
        | ((Order.payment_mode == "cod") & (Order.status == "delivered"))
    )
    return db.scalars(select(Order).where(earned).order_by(Order.created_at)).all()


def _period_key(created_at: datetime, period: Literal["daily", "weekly", "monthly"]) -> str:
    if created_at.tzinfo is None:
        created_at = created_at.replace(tzinfo=timezone.utc)
    if period == "daily":
        return created_at.date().isoformat()
    if period == "weekly":
        year, week, _ = created_at.isocalendar()
        return f"{year}-W{week:02d}"
    return created_at.strftime("%Y-%m")


@router.get("/reports/sales")
def sales_report(
    period: Literal["daily", "weekly", "monthly"] = "daily",
    _: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    totals: dict[str, int] = defaultdict(int)
    counts: dict[str, int] = defaultdict(int)
    for order in _sales_rows(db):
        key = _period_key(order.created_at, period)
        totals[key] += order.total_cents
        counts[key] += 1
    return [
        {"period": key, "orders": counts[key], "revenue_cents": totals[key]}
        for key in sorted(totals)
    ]


@router.get("/reports/sales.csv")
def export_sales_report(
    period: Literal["daily", "weekly", "monthly"] = "daily",
    _: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    report = sales_report(period=period, _=None, db=db)
    output = io.StringIO()
    writer = csv.DictWriter(output, fieldnames=["period", "orders", "revenue_cents"])
    writer.writeheader()
    writer.writerows(report)
    return Response(
        content=output.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="sales-{period}.csv"'},
    )


@router.get("/low-stock")
def low_stock(
    threshold: int = 5,
    _: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    if threshold < 0 or threshold > 10000:
        raise HTTPException(status_code=422, detail="Threshold must be between 0 and 10000")
    from app.entities import Product

    products = db.scalars(
        select(Product)
        .where(Product.active.is_(True), Product.stock_qty <= threshold)
        .order_by(Product.stock_qty, Product.brand)
    ).all()
    return [
        {
            "id": product.id,
            "brand": product.brand,
            "type": product.type,
            "stock_qty": product.stock_qty,
        }
        for product in products
    ]
