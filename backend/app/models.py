from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


Role = Literal["customer", "worker", "admin"]


class UserCreate(BaseModel):
    phone: str = Field(min_length=8, max_length=32, pattern=r"^\+?[1-9]\d{7,14}$")
    name: str | None = Field(default=None, max_length=120)


class OTPVerify(BaseModel):
    phone: str = Field(min_length=8, max_length=32)
    otp: str = Field(min_length=6, max_length=6, pattern=r"^\d{6}$")


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    phone: str
    name: str | None
    role: Role
    active: bool
    created_at: datetime


class AuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut
    firebase_custom_token: str | None = None


class DeviceTokenRegistration(BaseModel):
    token: str = Field(min_length=20, max_length=4096)
    platform: Literal["android", "ios"]


class ProductCreate(BaseModel):
    brand: str = Field(min_length=1, max_length=120)
    type: Literal["bar", "box"]
    price_cents: int = Field(ge=0)
    stock_qty: int = Field(ge=0, default=0)
    image_url: str | None = None


class ProductUpdate(BaseModel):
    brand: str | None = Field(default=None, min_length=1, max_length=120)
    type: Literal["bar", "box"] | None = None
    price_cents: int | None = Field(default=None, ge=0)
    stock_qty: int | None = Field(default=None, ge=0)
    image_url: str | None = None
    active: bool | None = None


class ProductOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    brand: str
    type: str
    price_cents: int
    stock_qty: int
    image_url: str | None
    active: bool


class OrderItemIn(BaseModel):
    product_id: int
    qty: int = Field(ge=1, le=100)


class OrderCreate(BaseModel):
    delivery_address: str = Field(min_length=5, max_length=1000)
    payment_mode: Literal["upi", "cod"]
    items: list[OrderItemIn] = Field(min_length=1, max_length=50)


class OrderItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    product_id: int
    qty: int
    unit_price_cents: int


class OrderOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    total_cents: int
    payment_mode: str
    status: str
    delivery_address: str
    qr_url: str | None
    assigned_to: int | None = Field(validation_alias="assigned_to_id")
    created_at: datetime
    promised_at: datetime
    delivered_at: datetime | None
    proof_photo_url: str | None
    items: list[OrderItemOut]


class WorkerCreate(BaseModel):
    phone: str = Field(min_length=8, max_length=32, pattern=r"^\+?[1-9]\d{7,14}$")
    name: str = Field(min_length=1, max_length=120)


class WorkerUpdate(BaseModel):
    active: bool


class WorkerAssignment(BaseModel):
    worker_id: int


class DeliveryStatusUpdate(BaseModel):
    status: Literal["preparing", "out_for_delivery"]


class DeliveryProof(BaseModel):
    otp: str = Field(min_length=6, max_length=6, pattern=r"^\d{6}$")


class PaymentCheckoutOut(BaseModel):
    order_id: int
    gateway_order_id: str
    amount_cents: int
    currency: str = "INR"
    qr_url: str


class PaymentVerify(BaseModel):
    order_id: int
    razorpay_order_id: str
    razorpay_payment_id: str
    razorpay_signature: str
