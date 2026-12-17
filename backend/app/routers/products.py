import os
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, Response, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.entities import OrderItem, Product, User
from app.models import ProductCreate, ProductOut, ProductUpdate
from app.security import get_current_user, require_roles
from app.services.firebase import (
    delete_product_image,
    load_product_image,
    save_product_image,
)

router = APIRouter()


@router.get("", response_model=list[ProductOut])
def list_products(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = select(Product).order_by(Product.brand, Product.type)
    if user.role != "admin":
        query = query.where(
            Product.active.is_(True),
            Product.stock_qty > 0,
            Product.price_cents > 0,
        )
    return db.scalars(query).all()


@router.get("/{product_id}", response_model=ProductOut)
def get_product(
    product_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    product = db.get(Product, product_id)
    if product is None or (
        user.role != "admin"
        and (not product.active or product.stock_qty <= 0 or product.price_cents <= 0)
    ):
        raise HTTPException(status_code=404, detail="Product not found")
    return product


@router.post("", response_model=ProductOut)
def create_product(
    payload: ProductCreate,
    _: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    product = Product(**payload.model_dump())
    db.add(product)
    db.commit()
    db.refresh(product)
    return product


@router.patch("/{product_id}", response_model=ProductOut)
def update_product(
    product_id: int,
    payload: ProductUpdate,
    _: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    product = db.get(Product, product_id)
    if product is None:
        raise HTTPException(status_code=404, detail="Product not found")
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(product, field, value)
    db.commit()
    db.refresh(product)
    return product


@router.delete("/{product_id}", status_code=204)
def delete_product(
    product_id: int,
    _: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    product = db.get(Product, product_id)
    if product is None:
        raise HTTPException(status_code=404, detail="Product not found")
    has_order_history = db.scalar(
        select(OrderItem.id).where(OrderItem.product_id == product_id).limit(1)
    )
    if has_order_history is not None:
        raise HTTPException(
            status_code=409,
            detail="This product appears in order history; hide it instead.",
        )
    try:
        delete_product_image(product.image_storage_key)
    except RuntimeError as error:
        raise HTTPException(status_code=503, detail=str(error)) from error
    db.delete(product)
    db.commit()


@router.post("/{product_id}/image", response_model=ProductOut)
async def upload_product_image(
    product_id: int,
    image: UploadFile = File(...),
    _: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    product = db.get(Product, product_id)
    if product is None:
        raise HTTPException(status_code=404, detail="Product not found")
    image_types = {
        "image/jpeg": ("jpeg", b"\xff\xd8\xff"),
        "image/png": ("png", b"\x89PNG\r\n\x1a\n"),
        "image/webp": ("webp", b"RIFF"),
    }
    image_type = image_types.get(image.content_type or "")
    if image_type is None:
        raise HTTPException(status_code=415, detail="Upload a JPEG, PNG, or WebP image")
    content = await image.read(5 * 1024 * 1024 + 1)
    if len(content) > 5 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="Product image must be 5 MB or smaller")
    extension, signature = image_type
    if not content.startswith(signature) or (extension == "webp" and content[8:12] != b"WEBP"):
        raise HTTPException(status_code=415, detail="File content is not a valid image")
    try:
        storage_key = save_product_image(product.id, content, extension)
    except RuntimeError as error:
        raise HTTPException(status_code=503, detail=str(error)) from error
    product.image_storage_key = storage_key
    product.image_url = f"/api/products/{product.id}/image"
    db.commit()
    db.refresh(product)
    return product


@router.get("/{product_id}/image", response_model=None)
def get_product_image(product_id: int, db: Session = Depends(get_db)) -> Response:
    product = db.get(Product, product_id)
    if product is None or not product.image_storage_key:
        raise HTTPException(status_code=404, detail="Product image not found")
    if product.image_storage_key.startswith("firebase:"):
        try:
            content, content_type = load_product_image(product.image_storage_key)
        except RuntimeError as error:
            raise HTTPException(status_code=503, detail=str(error)) from error
        return Response(content=content, media_type=content_type)
    upload_dir = Path(
        os.getenv(
            "LOCAL_UPLOAD_DIR",
            str(Path(__file__).resolve().parents[2] / "uploads"),
        )
    ).resolve()
    image_path = (upload_dir / "products" / product.image_storage_key).resolve()
    if image_path.parent != (upload_dir / "products").resolve() or not image_path.is_file():
        raise HTTPException(status_code=404, detail="Product image file not found")
    return FileResponse(image_path)
