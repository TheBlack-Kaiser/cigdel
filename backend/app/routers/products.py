from fastapi import APIRouter, HTTPException, Depends
from app.database import get_conn
from app.models import ProductCreate, ProductUpdate, ProductOut
from app.routers.users import require_age_verified

router = APIRouter()

@router.get("", response_model=list[ProductOut])
def list_products():
    with get_conn() as conn:
        rows = conn.execute("SELECT * FROM products ORDER BY brand, type").fetchall()
    return [ProductOut(**dict(r)) for r in rows]

@router.get("/{product_id}", response_model=ProductOut)
def get_product(product_id: int):
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM products WHERE id = ?", (product_id,)).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Product not found")
    return ProductOut(**dict(row))

@router.post("", response_model=ProductOut)
def create_product(product: ProductCreate, user_id: int):
    require_age_verified(user_id)
    with get_conn() as conn:
        cur = conn.execute(
            "INSERT INTO products (brand, type, price_cents, stock_qty, image_url) VALUES (?, ?, ?, ?, ?)",
            (product.brand, product.type, product.price_cents, product.stock_qty, product.image_url),
        )
        conn.commit()
        row = conn.execute("SELECT * FROM products WHERE id = ?", (cur.lastrowid,)).fetchone()
    return ProductOut(**dict(row))

@router.put("/{product_id}", response_model=ProductOut)
def update_product(product_id: int, product: ProductUpdate, user_id: int):
    require_age_verified(user_id)
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM products WHERE id = ?", (product_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Product not found")
        updates = {k: v for k, v in product.model_dump(exclude_unset=True).items()}
        if not updates:
            return ProductOut(**dict(row))
        set_clause = ", ".join(f"{k} = ?" for k in updates)
        values = list(updates.values()) + [product_id]
        conn.execute(f"UPDATE products SET {set_clause} WHERE id = ?", values)
        conn.commit()
        row = conn.execute("SELECT * FROM products WHERE id = ?", (product_id,)).fetchone()
    return ProductOut(**dict(row))

@router.delete("/{product_id}")
def delete_product(product_id: int, user_id: int):
    require_age_verified(user_id)
    with get_conn() as conn:
        row = conn.execute("SELECT id FROM products WHERE id = ?", (product_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Product not found")
        conn.execute("DELETE FROM products WHERE id = ?", (product_id,))
        conn.commit()
    return {"message": "deleted"}
