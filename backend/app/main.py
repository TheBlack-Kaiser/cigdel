import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import select, update

from app.database import SessionLocal, init_db
from app.entities import AppSetting, Product, User
from app.routers import admin, delivery, notifications, orders, payments, products, users
from app.security import validate_production_secrets


def _seed_admin() -> None:
    phone = os.getenv("ADMIN_PHONE")
    if not phone:
        return
    with SessionLocal() as db:
        admin_user = db.scalar(select(User).where(User.phone == phone))
        if admin_user is None:
            admin_user = User(phone=phone, name=os.getenv("ADMIN_NAME", "Owner"), role="admin")
            db.add(admin_user)
        else:
            admin_user.role = "admin"
            admin_user.active = True
        db.commit()


def _disable_legacy_workers() -> None:
    with SessionLocal() as db:
        db.execute(update(User).where(User.role == "worker").values(active=False))
        db.commit()


def _seed_chocolate_catalog() -> None:
    initial_setting = "chocolate_catalog_initialized"
    variants_setting = "chocolate_catalog_variants_v2"
    products = (
        ("Toblerone", "single"),
        ("Toblerone", "box"),
        ("Dairy Milk Silk", "single"),
        ("Dairy Milk Silk", "box"),
    )
    with SessionLocal() as db:
        needs_initial_migration = db.get(AppSetting, initial_setting) is None
        if needs_initial_migration:
            for product in db.scalars(select(Product)).all():
                product.active = False
            db.add(AppSetting(key=initial_setting, value="initialized"))

        if db.get(AppSetting, variants_setting) is None:
            for name, product_type in products:
                product = db.scalar(
                    select(Product).where(
                        Product.brand == name,
                        Product.type == product_type,
                    )
                )
                if product is None:
                    db.add(
                        Product(
                            brand=name,
                            type=product_type,
                            price_cents=0,
                            stock_qty=0,
                        )
                    )
                elif needs_initial_migration:
                    product.active = True
            db.add(AppSetting(key=variants_setting, value="initialized"))
        db.commit()


@asynccontextmanager
async def lifespan(_: FastAPI):
    validate_production_secrets()
    init_db()
    _disable_legacy_workers()
    _seed_admin()
    _seed_chocolate_catalog()
    yield


app = FastAPI(title="Chocolate Delivery API", lifespan=lifespan)

origins = [
    origin.strip()
    for origin in os.getenv(
        "CORS_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000"
    ).split(",")
    if origin.strip()
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=False,
    allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-Razorpay-Signature"],
)

app.include_router(users.router, prefix="/api/users", tags=["users"])
app.include_router(products.router, prefix="/api/products", tags=["products"])
app.include_router(orders.router, prefix="/api/orders", tags=["orders"])
app.include_router(payments.router, prefix="/api/payments", tags=["payments"])
app.include_router(delivery.router, prefix="/api/delivery", tags=["delivery"])
app.include_router(admin.router, prefix="/api/admin", tags=["admin"])
app.include_router(notifications.router, prefix="/api/notifications", tags=["notifications"])


@app.get("/api/health")
def health():
    return {"status": "ok"}
