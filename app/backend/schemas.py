from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, field_serializer, field_validator

from models import OrderStatus


def _money(value: Decimal) -> float:
    return float(value)


class ProductOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    description: str
    price: Decimal
    stock: int
    image_key: str | None
    image_url: str | None = None
    created_at: datetime

    @field_serializer("price")
    def serialize_price(self, value: Decimal) -> float:
        return _money(value)


class OrderItemIn(BaseModel):
    product_id: int
    quantity: int = Field(ge=1)


class OrderItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    product_id: int
    quantity: int
    unit_price: Decimal

    @field_serializer("unit_price")
    def serialize_unit_price(self, value: Decimal) -> float:
        return _money(value)


class OrderCreate(BaseModel):
    customer_name: str = Field(min_length=1, max_length=200)
    items: list[OrderItemIn] = Field(min_length=1)

    @field_validator("customer_name")
    @classmethod
    def customer_name_not_blank(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("customer_name não pode ser vazio")
        return cleaned


class OrderOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    customer_name: str
    status: OrderStatus
    total_amount: Decimal
    created_at: datetime
    items: list[OrderItemOut]

    @field_serializer("total_amount")
    def serialize_total(self, value: Decimal) -> float:
        return _money(value)


class OrderStatusUpdate(BaseModel):
    status: OrderStatus
