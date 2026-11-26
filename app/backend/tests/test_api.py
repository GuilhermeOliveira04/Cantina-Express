def _create_product(client, admin_headers, *, name="Pao", price="10.00", stock=5):
    response = client.post(
        "/api/products",
        headers=admin_headers,
        data={
            "name": name,
            "description": "Produto de teste",
            "price": price,
            "stock": str(stock),
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


def _product_stock(client, product_id):
    listed = client.get("/api/products")
    assert listed.status_code == 200, listed.text
    return next(item["stock"] for item in listed.json() if item["id"] == product_id)


def test_health_returns_database_connected(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "connected"}


def test_metrics_exposes_prometheus_counters(client):
    response = client.get("/metrics")
    assert response.status_code == 200
    body = response.text
    assert "http_requests_total" in body
    assert "orders_created_total" in body


def test_create_product_rejects_missing_or_invalid_api_key(client):
    payload = {"name": "Cafe", "description": "Curto", "price": "4.00", "stock": "2"}

    missing = client.post("/api/products", data=payload)
    assert missing.status_code == 401

    invalid = client.post("/api/products", data=payload, headers={"X-API-Key": "chave-errada"})
    assert invalid.status_code == 401

    assert client.get("/api/products").json() == []


def test_create_product_with_api_key_is_listed(client, admin_headers):
    created = _create_product(client, admin_headers, name="Suco", price="6.50", stock=8)

    listed = client.get("/api/products")
    assert listed.status_code == 200
    body = listed.json()
    assert len(body) == 1
    assert body[0]["id"] == created["id"]
    assert body[0]["name"] == "Suco"
    assert body[0]["price"] == 6.5
    assert body[0]["stock"] == 8


def test_create_order_with_stock_decrements_inventory(client, admin_headers):
    product = _create_product(client, admin_headers, price="12.50", stock=4)

    response = client.post(
        "/api/orders",
        json={
            "customer_name": "Ana",
            "items": [{"product_id": product["id"], "quantity": 2}],
        },
    )
    assert response.status_code == 201, response.text
    order = response.json()
    assert order["status"] == "RECEBIDO"
    assert order["customer_name"] == "Ana"
    assert order["total_amount"] == 25.0
    assert order["items"][0]["quantity"] == 2
    assert order["items"][0]["unit_price"] == 12.5
    assert _product_stock(client, product["id"]) == 2


def test_create_order_without_stock_returns_400_and_keeps_stock(client, admin_headers):
    product = _create_product(client, admin_headers, price="10.00", stock=1)

    response = client.post(
        "/api/orders",
        json={
            "customer_name": "Bruno",
            "items": [{"product_id": product["id"], "quantity": 3}],
        },
    )
    assert response.status_code == 400
    assert "Estoque insuficiente" in response.json()["detail"]
    assert _product_stock(client, product["id"]) == 1
    assert client.get("/api/orders").json() == []


def test_update_order_status_requires_api_key(client, admin_headers):
    product = _create_product(client, admin_headers, stock=2)
    created = client.post(
        "/api/orders",
        json={
            "customer_name": "Carla",
            "items": [{"product_id": product["id"], "quantity": 1}],
        },
    )
    assert created.status_code == 201, created.text
    order_id = created.json()["id"]

    missing = client.patch(f"/api/orders/{order_id}/status", json={"status": "PREPARANDO"})
    assert missing.status_code == 401

    invalid = client.patch(
        f"/api/orders/{order_id}/status",
        headers={"X-API-Key": "chave-errada"},
        json={"status": "PREPARANDO"},
    )
    assert invalid.status_code == 401
    assert client.get("/api/orders").json()[0]["status"] == "RECEBIDO"


def test_update_order_status_moves_from_received_to_ready(client, admin_headers):
    product = _create_product(client, admin_headers, stock=2)
    created = client.post(
        "/api/orders",
        json={
            "customer_name": "Diego",
            "items": [{"product_id": product["id"], "quantity": 1}],
        },
    )
    assert created.status_code == 201, created.text
    order_id = created.json()["id"]

    preparing = client.patch(
        f"/api/orders/{order_id}/status",
        headers=admin_headers,
        json={"status": "PREPARANDO"},
    )
    assert preparing.status_code == 200, preparing.text
    assert preparing.json()["status"] == "PREPARANDO"

    ready = client.patch(
        f"/api/orders/{order_id}/status",
        headers=admin_headers,
        json={"status": "PRONTO"},
    )
    assert ready.status_code == 200, ready.text
    assert ready.json()["status"] == "PRONTO"
