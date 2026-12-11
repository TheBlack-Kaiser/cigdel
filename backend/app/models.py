from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime

class UserCreate(BaseModel):
    phone: str
    name: Optional[str] = None

class UserOut(BaseModel):
    id: int
    phone: str
    name: Optional[str]
    age_verified: bool
    class Config:
        from_attributes = True

class ProductBase(BaseModel):
    brand: str
    type: str = Field(..., pattern="^(box|single)$")
    price_cents: int = Field(ge=0)
    stock_qty: int = Field(ge=0, default=0)
    image_url: Optional[str] = None

class ProductCreate(ProductBase):
    pass

class ProductUpdate(BaseModel):
    brand: Optional[str] = None
    type: Optional[str] = None
    price_cents: Optional[int] = Field(None, ge=0)
    stock_qty: Optional[int] = Field(None, ge=0)
    image_url: Optional[str] = None

class ProductOut(ProductBase):
    id: int
    class Config:
        from_attributes = True

class OrderItemIn(BaseModel):
    product_id: int
    qty: int = Field(ge=1)

class OrderCreate(BaseModel):
    delivery_address: str
    payment_mode: str = Field(..., pattern="^(upi|cod)$")
    items: List[OrderItemIn]

class OrderItemOut(BaseModel):
    id: int
    product_id: int
    qty: int
    unit_price_cents: int
    class Config:
        from_attributes = True

class OrderOut(BaseModel):
    id: int
    user_id: int
    total_cents: int
    payment_mode: str
    upi_ref: Optional[str]
    status: str
    qr_url: Optional[str]
    delivery_address: str
    assigned_to: Optional[str]
    created_at: str
    delivered_at: Optional[str]
    items: List[OrderItemOut] = []
    class Config:
        from_attributes = True

class PaymentVerify(BaseModel):
    order_id: int
    upi_ref: str

class DeliveryUpdate(BaseModel):
    order_id: int
    status: str = Field(..., pattern="^(preparing|out_for_delivery|delivered|cancelled)$")
    assigned_to: Optional[str] = None
    proof_photo_url: Optional[str] = None

class AgeVerify(BaseModel):
    user_id: int
    verified: bool
