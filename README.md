# GadgetMY Shop

Order & inventory system for GadgetMY (FastAPI + SQLAlchemy + plain HTML/JS).

## Run locally

Requires Python 3.14.

```bash
python -m venv .venv
# Windows:      .venv\Scripts\activate
# macOS/Linux:  source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env        # then set SECRET_KEY
uvicorn app.main:app --reload
```

- Health check: http://127.0.0.1:8000/health → `{"status": "ok"}`
- Shop: http://127.0.0.1:8000/shop/
- Admin: http://127.0.0.1:8000/admin/
- API docs: http://127.0.0.1:8000/docs

By default data is stored in SQLite at `./app.db`. Set `DATABASE_URL` to use Postgres in production.

### Demo data

```bash
python -m scripts.seed
```

Adds 8 gadget products (4 of them low on stock) to the database in `DATABASE_URL`.
Safe to re-run: existing SKUs are skipped.

## Run tests

```bash
pytest
```

Tests use a temporary SQLite database, so they never touch `app.db`.
CI (GitHub Actions) runs the same tests on every pull request and on pushes to `main`.
