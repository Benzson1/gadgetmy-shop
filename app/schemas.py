"""Pydantic request/response schemas."""
from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator


class HealthOut(BaseModel):
    status: str


# --- Products ---------------------------------------------------------------

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
Sku = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True, to_upper=True, min_length=1, max_length=64,
        pattern=r"^[A-Za-z0-9_-]+$",
    ),
]
Description = Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)]
PriceSen = Annotated[int, Field(gt=0, description="Price in sen (RM 1.00 = 100)")]
Threshold = Annotated[int, Field(ge=0)]
Note = Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)]


class ProductCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: Name
    sku: Sku
    description: Description | None = None
    price_sen: PriceSen
    stock: Annotated[int, Field(ge=0)] = 0
    low_stock_threshold: Threshold = 5
    is_active: bool = True


class ProductUpdate(BaseModel):
    """Partial update. Stock is not editable here; use a stock adjustment."""

    model_config = ConfigDict(extra="forbid")

    name: Name | None = None
    sku: Sku | None = None
    description: Description | None = None
    price_sen: PriceSen | None = None
    low_stock_threshold: Threshold | None = None
    is_active: bool | None = None

    @model_validator(mode="after")
    def no_null_for_required_fields(self):
        for field in ("name", "sku", "price_sen", "low_stock_threshold", "is_active"):
            if field in self.model_fields_set and getattr(self, field) is None:
                raise ValueError(f"{field} cannot be null")
        return self


class ProductOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    sku: str
    description: str | None
    price_sen: int
    stock: int
    low_stock_threshold: int
    is_active: bool
    is_low_stock: bool
    created_at: datetime
    updated_at: datetime


# --- Inventory --------------------------------------------------------------


class StockAdjustmentIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    change: int = Field(description="Positive adds stock, negative removes it")
    reason: Literal["restock", "adjustment"]
    note: Note | None = None

    @model_validator(mode="after")
    def check_change(self):
        if self.change == 0:
            raise ValueError("change must not be 0")
        if self.reason == "restock" and self.change < 0:
            raise ValueError("a restock must have a positive change")
        return self


class MovementOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    product_id: int
    change: int
    reason: str
    note: str | None
    created_at: datetime


class StockAdjustmentOut(BaseModel):
    product: ProductOut
    movement: MovementOut
