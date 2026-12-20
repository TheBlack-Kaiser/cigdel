import json
import logging
import os
import secrets
from datetime import datetime, timezone
from pathlib import Path
from threading import Lock

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.entities import DeviceToken, Order

logger = logging.getLogger(__name__)
_firebase_app = None
_firebase_lock = Lock()


class FirebaseAdminUnavailable(Exception):
    pass


class InvalidFirebaseIdToken(Exception):
    pass


def _get_firebase_app():
    global _firebase_app
    credentials_json = os.getenv("FIREBASE_SERVICE_ACCOUNT_JSON")
    if not credentials_json:
        return None
    if _firebase_app is not None:
        return _firebase_app
    with _firebase_lock:
        if _firebase_app is not None:
            return _firebase_app
        import firebase_admin
        from firebase_admin import credentials

        try:
            _firebase_app = firebase_admin.get_app()
        except ValueError:
            options = {}
            for key, env_name in (
                ("databaseURL", "FIREBASE_DATABASE_URL"),
                ("storageBucket", "FIREBASE_STORAGE_BUCKET"),
                ("projectId", "FIREBASE_PROJECT_ID"),
            ):
                if os.getenv(env_name):
                    options[key] = os.environ[env_name]
            _firebase_app = firebase_admin.initialize_app(
                credentials.Certificate(json.loads(credentials_json)),
                options or None,
            )
    return _firebase_app


def verify_firebase_id_token(id_token: str) -> dict:
    import firebase_admin
    from firebase_admin import auth

    try:
        app = _get_firebase_app()
    except (ValueError, json.JSONDecodeError) as exc:
        logger.exception("Firebase Admin could not be initialized")
        raise FirebaseAdminUnavailable from exc
    if app is None:
        raise FirebaseAdminUnavailable

    try:
        return auth.verify_id_token(id_token, app=app, check_revoked=True)
    except (
        auth.InvalidIdTokenError,
        auth.ExpiredIdTokenError,
        auth.RevokedIdTokenError,
    ) as exc:
        raise InvalidFirebaseIdToken from exc
    except firebase_admin.exceptions.FirebaseError as exc:
        logger.exception("Firebase ID token verification failed")
        raise FirebaseAdminUnavailable from exc


def create_firebase_custom_token(user_id: int, role: str) -> str | None:
    app = _get_firebase_app()
    if app is None:
        return None
    from firebase_admin import auth

    token = auth.create_custom_token(
        str(user_id),
        developer_claims={"role": role},
        app=app,
    )
    return token.decode("utf-8")


def publish_order_update(db: Session, order: Order) -> None:
    app = _get_firebase_app()
    if app is None:
        logger.warning("Firebase is not configured; order updates are not being pushed")
        return

    from firebase_admin import db as firebase_db
    from firebase_admin import exceptions as firebase_exceptions
    from firebase_admin import messaging

    event = {
        "order_id": order.id,
        "customer_id": str(order.user_id),
        "status": order.status,
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }
    database_url = os.getenv("FIREBASE_DATABASE_URL")
    if database_url:
        try:
            firebase_db.reference(f"orders/{order.id}", app=app).set(event)
            firebase_db.reference(
                f"users/{order.user_id}/orders/{order.id}",
                app=app,
            ).set(event)
        except firebase_exceptions.FirebaseError:
            logger.exception("Could not publish order %s to Firebase Realtime Database", order.id)
    else:
        logger.warning("FIREBASE_DATABASE_URL is missing; realtime order updates are disabled")

    tokens = db.scalars(
        select(DeviceToken.token).where(DeviceToken.user_id == order.user_id)
    ).all()
    for token in tokens:
        try:
            messaging.send(
                messaging.Message(
                    notification=messaging.Notification(
                        title=f"Order #{order.id} update",
                        body=f"Status: {order.status.replace('_', ' ')}",
                    ),
                    data={key: str(value or "") for key, value in event.items()},
                    token=token,
                ),
                app=app,
            )
        except firebase_exceptions.FirebaseError:
            logger.exception("Could not send order update notification for order %s", order.id)


def save_delivery_proof(order_id: int, content: bytes, extension: str) -> tuple[str, str | None]:
    app = _get_firebase_app()
    if app is not None:
        from firebase_admin import exceptions as firebase_exceptions
        from firebase_admin import storage

        bucket_name = os.getenv("FIREBASE_STORAGE_BUCKET")
        if not bucket_name:
            raise RuntimeError("FIREBASE_STORAGE_BUCKET is required for delivery proof uploads")
        object_name = f"delivery-proofs/{order_id}/{secrets.token_urlsafe(18)}.{extension}"
        try:
            blob = storage.bucket(bucket_name, app=app).blob(object_name)
            content_type = "image/jpeg" if extension == "jpeg" else f"image/{extension}"
            blob.upload_from_string(content, content_type=content_type)
            return f"/api/delivery/orders/{order_id}/proof-photo", f"firebase:{object_name}"
        except firebase_exceptions.FirebaseError as exc:
            logger.exception("Could not store delivery proof for order %s", order_id)
            raise RuntimeError("Delivery proof storage failed") from exc

    if os.getenv("RENDER"):
        raise RuntimeError("Configure Firebase Storage before uploading delivery proof on Render")
    upload_dir = Path(
        os.getenv(
            "LOCAL_UPLOAD_DIR",
            str(Path(__file__).resolve().parents[2] / "uploads" / "delivery-proofs"),
        )
    )
    upload_dir.mkdir(parents=True, exist_ok=True)
    filename = f"{secrets.token_urlsafe(18)}.{extension}"
    (upload_dir / filename).write_bytes(content)
    return f"/api/delivery/orders/{order_id}/proof-photo", filename


def load_delivery_proof(storage_key: str) -> tuple[bytes, str]:
    app = _get_firebase_app()
    bucket_name = os.getenv("FIREBASE_STORAGE_BUCKET")
    if app is None or not bucket_name or not storage_key.startswith("firebase:"):
        raise RuntimeError("Firebase Storage is not configured for this proof photo")
    from firebase_admin import exceptions as firebase_exceptions
    from firebase_admin import storage

    object_name = storage_key.removeprefix("firebase:")
    try:
        blob = storage.bucket(bucket_name, app=app).blob(object_name)
        content = blob.download_as_bytes()
    except firebase_exceptions.FirebaseError as exc:
        logger.exception("Could not retrieve delivery proof object %s", object_name)
        raise RuntimeError("Delivery proof retrieval failed") from exc
    content_type = blob.content_type or "application/octet-stream"
    return content, content_type


def save_product_image(product_id: int, content: bytes, extension: str) -> str:
    app = _get_firebase_app()
    if app is not None:
        from firebase_admin import exceptions as firebase_exceptions
        from firebase_admin import storage

        bucket_name = os.getenv("FIREBASE_STORAGE_BUCKET")
        if not bucket_name:
            raise RuntimeError("FIREBASE_STORAGE_BUCKET is required for product image uploads")
        object_name = f"products/{product_id}/{secrets.token_urlsafe(18)}.{extension}"
        content_type = "image/jpeg" if extension == "jpeg" else f"image/{extension}"
        try:
            storage.bucket(bucket_name, app=app).blob(object_name).upload_from_string(
                content,
                content_type=content_type,
            )
        except firebase_exceptions.FirebaseError as exc:
            logger.exception("Could not store product image for product %s", product_id)
            raise RuntimeError("Product image storage failed") from exc
        return f"firebase:{object_name}"

    if os.getenv("RENDER"):
        raise RuntimeError("Configure Firebase Storage before uploading product images on Render")
    upload_dir = Path(
        os.getenv(
            "LOCAL_UPLOAD_DIR",
            str(Path(__file__).resolve().parents[2] / "uploads"),
        )
    )
    product_dir = upload_dir / "products"
    product_dir.mkdir(parents=True, exist_ok=True)
    filename = f"{secrets.token_urlsafe(18)}.{extension}"
    (product_dir / filename).write_bytes(content)
    return filename


def load_product_image(storage_key: str) -> tuple[bytes, str]:
    app = _get_firebase_app()
    bucket_name = os.getenv("FIREBASE_STORAGE_BUCKET")
    if app is None or not bucket_name or not storage_key.startswith("firebase:"):
        raise RuntimeError("Firebase Storage is not configured for this product image")
    from firebase_admin import exceptions as firebase_exceptions
    from firebase_admin import storage

    object_name = storage_key.removeprefix("firebase:")
    try:
        blob = storage.bucket(bucket_name, app=app).blob(object_name)
        content = blob.download_as_bytes()
    except firebase_exceptions.FirebaseError as exc:
        logger.exception("Could not retrieve product image object %s", object_name)
        raise RuntimeError("Product image retrieval failed") from exc
    return content, blob.content_type or "application/octet-stream"


def delete_product_image(storage_key: str | None) -> None:
    if not storage_key:
        return
    if storage_key.startswith("firebase:"):
        app = _get_firebase_app()
        bucket_name = os.getenv("FIREBASE_STORAGE_BUCKET")
        if app is None or not bucket_name:
            raise RuntimeError("Firebase Storage is not configured for this product image")
        from firebase_admin import exceptions as firebase_exceptions
        from firebase_admin import storage

        object_name = storage_key.removeprefix("firebase:")
        try:
            storage.bucket(bucket_name, app=app).blob(object_name).delete()
        except firebase_exceptions.FirebaseError as exc:
            logger.exception("Could not delete product image object %s", object_name)
            raise RuntimeError("Product image deletion failed") from exc
        return

    upload_dir = Path(
        os.getenv(
            "LOCAL_UPLOAD_DIR",
            str(Path(__file__).resolve().parents[2] / "uploads"),
        )
    ).resolve()
    product_dir = (upload_dir / "products").resolve()
    image_path = (product_dir / storage_key).resolve()
    if image_path.parent != product_dir:
        raise RuntimeError("Invalid product image storage key")
    try:
        image_path.unlink(missing_ok=True)
    except OSError as exc:
        logger.exception("Could not delete local product image %s", image_path)
        raise RuntimeError("Product image deletion failed") from exc
