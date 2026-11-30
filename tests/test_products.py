import pytest

API = "/api/products"


def make_product(client, **overrides):
    payload = {
        "name": "Wireless Earbuds",
        "sku": "AUD-EB-01",
        "price_sen": 19900,
        "stock": 10,
    }
    payload.update(overrides)
    response = client.post(API, json=payload)
    assert response.status_code == 201, response.text
    return response.json()


def adjust(client, product_id, change, reason="adjustment", note=None):
    return client.post(
        f"{API}/{product_id}/stock-adjustments",
        json={"change": change, "reason": reason, "note": note},
    )


# --- create ---------------------------------------------------------------


def test_create_product(client):
    product = make_product(client, sku=" aud-eb-01 ", description="ANC earbuds")
    assert product["id"] > 0
    assert product["sku"] == "AUD-EB-01"  # trimmed and upper-cased
    assert product["price_sen"] == 19900
    assert product["stock"] == 10
    assert product["low_stock_threshold"] == 5
    assert product["is_active"] is True
    assert product["is_low_stock"] is False

    fetched = client.get(f"{API}/{product['id']}")
    assert fetched.status_code == 200
    assert fetched.json() == product


def test_initial_stock_is_logged_as_restock(client):
    product = make_product(client, stock=10)
    movements = client.get(f"{API}/{product['id']}/movements").json()
    assert [(m["change"], m["reason"]) for m in movements] == [(10, "restock")]


@pytest.mark.parametrize("price", [0, -100])
def test_price_must_be_positive(client, price):
    response = client.post(API, json={"name": "X", "sku": "X-1", "price_sen": price})
    assert response.status_code == 422


def test_invalid_product_input_returns_422(client):
    assert client.post(API, json={"name": "", "sku": "A", "price_sen": 1}).status_code == 422
    assert client.post(API, json={"name": "A", "sku": "bad sku!", "price_sen": 1}).status_code == 422
    assert client.post(API, json={"name": "A", "sku": "A", "price_sen": 1, "stock": -1}).status_code == 422


def test_duplicate_sku_returns_409(client):
    make_product(client, sku="DUP-1")
    response = client.post(API, json={"name": "Other", "sku": "dup-1", "price_sen": 100})
    assert response.status_code == 409
    assert "DUP-1" in response.json()["detail"]


# --- read / update / deactivate -------------------------------------------


def test_get_missing_product_returns_404(client):
    assert client.get(f"{API}/999").status_code == 404


def test_list_search_and_active_filter(client):
    a = make_product(client, name="Power Bank 20000", sku="PWR-PB-20K")
    b = make_product(client, name="USB-C Charger", sku="PWR-GAN-65")
    make_product(client, name="Smart Watch", sku="WCH-S3")
    client.post(f"{API}/{b['id']}/deactivate")

    names = lambda r: sorted(p["name"] for p in r.json())  # noqa: E731
    assert len(client.get(API).json()) == 3
    assert names(client.get(API, params={"q": "pwr"})) == ["Power Bank 20000", "USB-C Charger"]
    assert names(client.get(API, params={"q": "watch"})) == ["Smart Watch"]
    assert names(client.get(API, params={"active": "true"})) == ["Power Bank 20000", "Smart Watch"]
    assert names(client.get(API, params={"active": "false"})) == ["USB-C Charger"]
    assert names(client.get(API, params={"q": "pwr", "active": "true"})) == [a["name"]]
    # LIKE wildcards in the search term are treated literally
    assert client.get(API, params={"q": "%"}).json() == []


def test_update_product(client):
    product = make_product(client)
    response = client.patch(
        f"{API}/{product['id']}", json={"price_sen": 17900, "low_stock_threshold": 20}
    )
    assert response.status_code == 200
    body = response.json()
    assert body["price_sen"] == 17900
    assert body["is_low_stock"] is True  # stock 10 < threshold 20
    assert body["name"] == product["name"]


def test_update_rejects_bad_input(client):
    product = make_product(client)
    other = make_product(client, sku="OTHER-1")
    url = f"{API}/{product['id']}"
    assert client.patch(url, json={"price_sen": 0}).status_code == 422
    assert client.patch(url, json={"name": None}).status_code == 422
    assert client.patch(url, json={"stock": 999}).status_code == 422  # stock only via adjustments
    assert client.patch(url, json={"sku": other["sku"]}).status_code == 409
    assert client.patch(f"{API}/999", json={"name": "X"}).status_code == 404


def test_deactivate_product(client):
    product = make_product(client)
    response = client.post(f"{API}/{product['id']}/deactivate")
    assert response.status_code == 200
    assert response.json()["is_active"] is False
    assert client.get(f"{API}/{product['id']}").json()["is_active"] is False
    assert client.post(f"{API}/999/deactivate").status_code == 404


# --- stock adjustments & movements ----------------------------------------


def test_stock_adjustment_logs_movement(client):
    product = make_product(client, stock=10)
    response = adjust(client, product["id"], 15, reason="restock", note="Supplier PO-123")
    assert response.status_code == 201
    body = response.json()
    assert body["product"]["stock"] == 25
    assert body["movement"]["change"] == 15
    assert body["movement"]["reason"] == "restock"
    assert body["movement"]["note"] == "Supplier PO-123"

    response = adjust(client, product["id"], -3, note="Damaged in storage")
    assert response.status_code == 201
    assert response.json()["product"]["stock"] == 22

    movements = client.get(f"{API}/{product['id']}/movements").json()
    assert [(m["change"], m["reason"]) for m in movements] == [
        (-3, "adjustment"),
        (15, "restock"),
        (10, "restock"),
    ]
    assert movements[0]["note"] == "Damaged in storage"


def test_adjustment_below_zero_returns_409_and_changes_nothing(client):
    product = make_product(client, stock=4)
    response = adjust(client, product["id"], -5)
    assert response.status_code == 409
    assert product["sku"] in response.json()["detail"]

    assert client.get(f"{API}/{product['id']}").json()["stock"] == 4
    movements = client.get(f"{API}/{product['id']}/movements").json()
    assert len(movements) == 1  # only the initial stock

    # Taking stock exactly to zero is allowed.
    assert adjust(client, product["id"], -4).json()["product"]["stock"] == 0


def test_invalid_adjustments_return_422(client):
    product = make_product(client)
    assert adjust(client, product["id"], 0).status_code == 422
    assert adjust(client, product["id"], -1, reason="restock").status_code == 422
    assert adjust(client, product["id"], 1, reason="order").status_code == 422  # orders only
    assert adjust(client, 999, 1).status_code == 404
    assert client.get(f"{API}/999/movements").status_code == 404


# --- low stock -------------------------------------------------------------


def test_low_stock_list(client):
    make_product(client, name="Plenty", sku="P-1", stock=50)
    make_product(client, name="At threshold", sku="P-2", stock=5)  # 5 < 5 is false
    make_product(client, name="Just below", sku="P-3", stock=4)
    make_product(client, name="Empty", sku="P-4", stock=0)
    make_product(client, name="Custom threshold", sku="P-5", stock=8, low_stock_threshold=10)
    inactive = make_product(client, name="Inactive low", sku="P-6", stock=1)
    client.post(f"{API}/{inactive['id']}/deactivate")

    response = client.get(f"{API}/low-stock")
    assert response.status_code == 200
    names = [p["name"] for p in response.json()]
    assert names == ["Empty", "Just below", "Custom threshold"]  # lowest stock first
    assert all(p["is_low_stock"] for p in response.json())


def test_low_stock_updates_after_adjustment(client):
    product = make_product(client, stock=6)
    assert client.get(f"{API}/low-stock").json() == []
    adjust(client, product["id"], -2)
    assert [p["id"] for p in client.get(f"{API}/low-stock").json()] == [product["id"]]
