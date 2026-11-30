"""Stock-changing operations shared by the API, the seed script and (later) orders.

These helpers do NOT commit: the caller owns the transaction, so several stock
changes (e.g. all lines of one order) can succeed or roll back together.
"""
import logging

from sqlalchemy import update
from sqlalchemy.orm import Session

from app.models import InventoryMovement, Product, utcnow
from app.schemas import ProductCreate

logger = logging.getLogger("gadgetmy.inventory")


class InsufficientStock(Exception):
    def __init__(self, product_id: int):
        super().__init__(f"Insufficient stock for product {product_id}")
        self.product_id = product_id


def change_stock(
    db: Session, product_id: int, change: int, reason: str, note: str | None = None
) -> InventoryMovement:
    """Atomically apply `change` to a product's stock and record the movement.

    Uses one conditional UPDATE so concurrent requests can never drive stock
    below zero. Raises InsufficientStock if the change would do that (or if the
    product does not exist; callers check existence first for a clean 404).
    """
    result = db.execute(
        update(Product)
        .where(Product.id == product_id, Product.stock + change >= 0)
        .values(stock=Product.stock + change, updated_at=utcnow())
        .execution_options(synchronize_session=False)
    )
    if result.rowcount != 1:
        raise InsufficientStock(product_id)

    movement = InventoryMovement(product_id=product_id, change=change, reason=reason, note=note)
    db.add(movement)
    db.flush()
    logger.info(
        "Stock changed: product_id=%s change=%+d reason=%s", product_id, change, reason
    )
    return movement


def create_product(db: Session, data: ProductCreate) -> Product:
    """Add a product; any initial stock is logged as a restock movement."""
    fields = data.model_dump(exclude={"stock"})
    product = Product(**fields, stock=0)
    db.add(product)
    db.flush()  # assigns product.id; raises IntegrityError on duplicate SKU
    if data.stock > 0:
        change_stock(db, product.id, data.stock, "restock", "Initial stock")
    return product
