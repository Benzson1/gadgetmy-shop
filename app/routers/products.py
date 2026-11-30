"""Products and inventory API (staff)."""
import logging

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db import get_db
from app.inventory import InsufficientStock, change_stock, create_product
from app.models import InventoryMovement, Product
from app.schemas import (
    MovementOut,
    ProductCreate,
    ProductOut,
    ProductUpdate,
    StockAdjustmentIn,
    StockAdjustmentOut,
)

logger = logging.getLogger("gadgetmy.products")

# TODO(#4): protect every route here with a staff-login dependency, e.g.
#   APIRouter(prefix="/api/products", dependencies=[Depends(require_staff)])
# The customer shop will get its own read-only endpoints for active products.
router = APIRouter(prefix="/api/products", tags=["products"])


def _get_product_or_404(db: Session, product_id: int) -> Product:
    product = db.get(Product, product_id)
    if product is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Product not found")
    return product


def _ensure_sku_free(db: Session, sku: str, exclude_id: int | None = None) -> None:
    query = select(Product.id).where(Product.sku == sku)
    if exclude_id is not None:
        query = query.where(Product.id != exclude_id)
    if db.scalar(query) is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, f"SKU {sku} already exists")


def _commit_or_409(db: Session, sku: str) -> None:
    """Commit; a unique-SKU race that slipped past the pre-check becomes a 409."""
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, f"SKU {sku} already exists")


@router.post("", response_model=ProductOut, status_code=status.HTTP_201_CREATED)
def create(data: ProductCreate, db: Session = Depends(get_db)) -> Product:
    _ensure_sku_free(db, data.sku)
    try:
        product = create_product(db, data)
    except IntegrityError:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, f"SKU {data.sku} already exists")
    _commit_or_409(db, data.sku)
    db.refresh(product)
    logger.info("Product created: id=%s sku=%s stock=%s", product.id, product.sku, product.stock)
    return product


@router.get("", response_model=list[ProductOut])
def list_products(
    q: str | None = Query(None, max_length=100, description="Search in name or SKU"),
    active: bool | None = Query(None, description="Filter by active status"),
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
) -> list[Product]:
    query = select(Product)
    if q and q.strip():
        term = q.strip()
        query = query.where(
            or_(
                Product.name.icontains(term, autoescape=True),
                Product.sku.icontains(term, autoescape=True),
            )
        )
    if active is not None:
        query = query.where(Product.is_active == active)
    query = query.order_by(Product.name, Product.id).limit(limit).offset(offset)
    return list(db.scalars(query))


# Declared before /{product_id} so "low-stock" is not parsed as an id.
@router.get("/low-stock", response_model=list[ProductOut])
def list_low_stock(db: Session = Depends(get_db)) -> list[Product]:
    """Active products whose stock is below their own threshold, lowest first."""
    query = (
        select(Product)
        .where(Product.is_active.is_(True), Product.stock < Product.low_stock_threshold)
        .order_by(Product.stock, Product.name)
    )
    return list(db.scalars(query))


@router.get("/{product_id}", response_model=ProductOut)
def get_product(product_id: int, db: Session = Depends(get_db)) -> Product:
    return _get_product_or_404(db, product_id)


@router.patch("/{product_id}", response_model=ProductOut)
def update_product(
    product_id: int, data: ProductUpdate, db: Session = Depends(get_db)
) -> Product:
    product = _get_product_or_404(db, product_id)
    changes = data.model_dump(exclude_unset=True)
    if "sku" in changes:
        _ensure_sku_free(db, changes["sku"], exclude_id=product_id)
    for field, value in changes.items():
        setattr(product, field, value)
    _commit_or_409(db, product.sku)
    db.refresh(product)
    if changes:
        logger.info("Product updated: id=%s fields=%s", product.id, sorted(changes))
    return product


@router.post("/{product_id}/deactivate", response_model=ProductOut)
def deactivate_product(product_id: int, db: Session = Depends(get_db)) -> Product:
    product = _get_product_or_404(db, product_id)
    if product.is_active:
        product.is_active = False
        db.commit()
        db.refresh(product)
        logger.info("Product deactivated: id=%s sku=%s", product.id, product.sku)
    return product


@router.post(
    "/{product_id}/stock-adjustments",
    response_model=StockAdjustmentOut,
    status_code=status.HTTP_201_CREATED,
)
def adjust_stock(
    product_id: int, data: StockAdjustmentIn, db: Session = Depends(get_db)
) -> StockAdjustmentOut:
    product = _get_product_or_404(db, product_id)
    try:
        movement = change_stock(db, product_id, data.change, data.reason, data.note)
    except InsufficientStock:
        db.rollback()
        db.refresh(product)
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"Not enough stock for {product.name} ({product.sku}): "
            f"have {product.stock}, change {data.change}",
        )
    db.commit()
    db.refresh(product)
    return StockAdjustmentOut(
        product=ProductOut.model_validate(product),
        movement=MovementOut.model_validate(movement),
    )


@router.get("/{product_id}/movements", response_model=list[MovementOut])
def list_movements(
    product_id: int,
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
) -> list[InventoryMovement]:
    _get_product_or_404(db, product_id)
    query = (
        select(InventoryMovement)
        .where(InventoryMovement.product_id == product_id)
        .order_by(InventoryMovement.created_at.desc(), InventoryMovement.id.desc())
        .limit(limit)
        .offset(offset)
    )
    return list(db.scalars(query))
