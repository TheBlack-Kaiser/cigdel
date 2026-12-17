import os
from collections.abc import Generator
from datetime import datetime, timedelta

from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker


def _database_url() -> str:
    url = os.getenv("DATABASE_URL", "sqlite:///./chocolate_delivery.db")
    if url.startswith("postgres://"):
        return "postgresql+psycopg://" + url.removeprefix("postgres://")
    if url.startswith("postgresql://"):
        return "postgresql+psycopg://" + url.removeprefix("postgresql://")
    return url


DATABASE_URL = _database_url()
engine_options = {"pool_pre_ping": True}
if DATABASE_URL.startswith("sqlite:"):
    engine_options["connect_args"] = {"check_same_thread": False}

engine = create_engine(DATABASE_URL, **engine_options)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


def get_db() -> Generator[Session, None, None]:
    with SessionLocal() as session:
        yield session


def init_db() -> None:
    from app import entities  # noqa: F401

    legacy_columns = {
        "users": {
            "role": "VARCHAR(16) NOT NULL DEFAULT 'customer'",
            "active": "BOOLEAN NOT NULL DEFAULT TRUE",
            "date_of_birth": "DATE",
        },
        "products": {
            "active": "BOOLEAN NOT NULL DEFAULT TRUE",
            "image_storage_key": "VARCHAR(255)",
        },
        "orders": {
            "assigned_to_id": "INTEGER REFERENCES users(id)",
            "worker_earning_cents": "INTEGER NOT NULL DEFAULT 0",
            "gateway_order_id": "VARCHAR(128)",
            "id_checked": "BOOLEAN NOT NULL DEFAULT FALSE",
            "delivery_otp_hash": "VARCHAR(64)",
            "delivery_otp_expires_at": "TIMESTAMP",
            "proof_photo_url": "TEXT",
            "proof_photo_storage_key": "VARCHAR(255)",
            "promised_at": "TIMESTAMP",
        },
        "payments": {"gateway_payment_id": "VARCHAR(128)"},
    }
    inspector = inspect(engine)
    existing_tables = set(inspector.get_table_names())
    with engine.begin() as connection:
        for table_name, columns in legacy_columns.items():
            if table_name not in existing_tables:
                continue
            existing_columns = {
                column["name"] for column in inspect(connection).get_columns(table_name)
            }
            for column_name, declaration in columns.items():
                if column_name not in existing_columns:
                    connection.execute(
                        text(f"ALTER TABLE {table_name} ADD COLUMN {column_name} {declaration}")
                    )

        if "orders" in existing_tables:
            old_orders = connection.execute(
                text("SELECT id, created_at FROM orders WHERE promised_at IS NULL")
            ).all()
            for order_id, created_at in old_orders:
                try:
                    created = (
                        created_at
                        if isinstance(created_at, datetime)
                        else datetime.fromisoformat(str(created_at))
                    )
                    promised_at = created + timedelta(minutes=10)
                except (TypeError, ValueError):
                    promised_at = datetime.utcnow() + timedelta(minutes=10)
                connection.execute(
                    text("UPDATE orders SET promised_at = :promised_at WHERE id = :order_id"),
                    {"promised_at": promised_at, "order_id": order_id},
                )

    Base.metadata.create_all(bind=engine)
    with engine.begin() as connection:
        connection.execute(text("UPDATE products SET type = 'single' WHERE type = 'bar'"))
