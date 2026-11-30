"""Add demo gadget products to the database in DATABASE_URL.

Usage (from the project root):
    python -m scripts.seed

Safe to run more than once: products whose SKU already exists are skipped.
"""
import logging
import sys
from pathlib import Path

from dotenv import load_dotenv

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
load_dotenv()  # before app.db reads DATABASE_URL

from sqlalchemy import select  # noqa: E402

from app import models  # noqa: E402,F401
from app.db import Base, SessionLocal, engine  # noqa: E402
from app.inventory import create_product  # noqa: E402
from app.models import Product  # noqa: E402
from app.schemas import ProductCreate  # noqa: E402

# Prices in sen. Items marked "low" start below their threshold.
PRODUCTS = [
    dict(name="Wireless Earbuds Pro", sku="AUD-EBP-01", price_sen=29900, stock=42,
         description="Active noise cancelling, 30h battery with charging case."),
    dict(name="65W GaN USB-C Charger", sku="PWR-GAN-65", price_sen=12900, stock=3,  # low
         description="3-port (2C+1A) fast charger, foldable UK plug."),
    dict(name="20000mAh Power Bank", sku="PWR-PB-20K", price_sen=15900, stock=18,
         description="22.5W fast charging, USB-C in/out, airline safe."),
    dict(name="Smart Watch S3", sku="WCH-S3-BLK", price_sen=49900, stock=2,  # low
         low_stock_threshold=5,
         description="AMOLED display, GPS, heart-rate and SpO2, 7-day battery."),
    dict(name="Mechanical Keyboard 75%", sku="KBD-M75-BRN", price_sen=34900, stock=11,
         description="Hot-swappable brown switches, Bluetooth + 2.4GHz + wired."),
    dict(name="Wireless Ergonomic Mouse", sku="MSE-ERG-01", price_sen=13900, stock=0,  # low
         description="Silent clicks, 4000 DPI, multi-device pairing."),
    dict(name="Portable Bluetooth Speaker", sku="AUD-SPK-MINI", price_sen=18900, stock=25,
         low_stock_threshold=10,
         description="IPX7 waterproof, 12h playtime, built-in mic."),
    dict(name="1080p Webcam with Ring Light", sku="CAM-WEB-1080", price_sen=21900, stock=7,  # low
         low_stock_threshold=8,
         description="Auto-focus, dual mics, adjustable ring light, USB-C."),
]


def seed() -> None:
    Base.metadata.create_all(bind=engine)
    added = skipped = 0
    with SessionLocal() as db:
        for item in PRODUCTS:
            data = ProductCreate(**item)
            if db.scalar(select(Product.id).where(Product.sku == data.sku)) is not None:
                skipped += 1
                continue
            create_product(db, data)
            added += 1
        db.commit()
    print(f"Seed done: {added} added, {skipped} already present.")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    seed()
