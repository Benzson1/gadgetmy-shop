# GadgetMY Shop — project context

Order & inventory system for GadgetMY, a Malaysian e-commerce client selling limited-stock gadgets.

## Users
- Customers: browse products, cart, checkout (no login, no payment in v1).
- Staff: login required; manage products, stock, orders; see dashboard and low stock.

## Tech (do not change without asking)
- Python 3.14, FastAPI, SQLAlchemy 2.0, Pydantic v2.
- SQLite locally, Postgres in production. Read DATABASE_URL from env (default sqlite:///./app.db).
- Frontend: plain HTML + vanilla JavaScript in /static, served by FastAPI. /shop for customers, /admin for staff.
- Sessions: Starlette SessionMiddleware, SECRET_KEY from env. Password hashing: hashlib.scrypt from the standard library.
- Config from .env via python-dotenv; keep .env.example up to date.
- Tests: pytest + FastAPI TestClient with a temporary SQLite database.

## Structure
app/main.py, app/db.py, app/models.py, app/schemas.py, app/routers/*.py, static/, tests/

## Business rules
- Money stored as integer sen (price_sen). price > 0.
- stock >= 0. Each product has low_stock_threshold (default 5). Low stock = stock < threshold.
- Order item quantity 1–10; max 20 items per order. Customer name required, email must be valid.
- Never oversell: inside ONE transaction, decrease stock with a conditional UPDATE
  (UPDATE ... SET stock = stock - :q WHERE id = :id AND stock >= :q). If any item fails, roll back the whole order and return 409 naming the product.
- Order status: pending -> paid -> shipped. Cancel allowed from pending or paid and restores stock. Invalid transition -> 409.
- Every stock change writes an inventory_movements row (product_id, change, reason: restock|adjustment|order|cancel, note, created_at).
- Deactivated products cannot be ordered.

## Code rules
- Parameterized queries only; never build SQL with strings.
- Validate on the backend; the frontend check is only for UX.
- Status codes: 400 bad request, 401 not logged in, 404 not found, 409 conflict, 422 invalid input.
- Never use innerHTML with user data; use textContent.
- Log important events (order created, stock changed, login failed) with the logging module.
- Keep it simple. No extra frameworks, no over-engineering.