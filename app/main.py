"""FastAPI application entry point."""
import logging
import os

from dotenv import load_dotenv

load_dotenv()  # must run before app.db reads DATABASE_URL

from fastapi import FastAPI  # noqa: E402
from fastapi.staticfiles import StaticFiles  # noqa: E402
from starlette.middleware.sessions import SessionMiddleware  # noqa: E402

from app import models  # noqa: E402,F401  (registers models on Base.metadata)
from app.db import Base, engine  # noqa: E402
from app.routers import health, products  # noqa: E402

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO").upper(),
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
logger = logging.getLogger("gadgetmy")

SECRET_KEY = os.getenv("SECRET_KEY")
if not SECRET_KEY:
    logger.warning("SECRET_KEY not set; using an insecure development key")
    SECRET_KEY = "dev-insecure-key"

Base.metadata.create_all(bind=engine)

app = FastAPI(title="GadgetMY Shop")
app.add_middleware(SessionMiddleware, secret_key=SECRET_KEY)
app.include_router(health.router)
app.include_router(products.router)
app.mount("/shop", StaticFiles(directory="static/shop", html=True), name="shop")
app.mount("/admin", StaticFiles(directory="static/admin", html=True), name="admin")

logger.info("GadgetMY Shop started")
