from conftest import login
from db import get_db

VALID_FORM = {"customer": "Ana", "item_id": "2", "quantity": "2"}

def test_home_loads(client):
    response = client.get("/")
    assert response.status_code == 200
    assert b"Welcome to" in response.data

def test_menu_loads(client):
    response = client.get("/menu")
    assert response.status_code == 200
    assert b"Cortadito" in response.data

def test_customer_order_is_saved(app, client):
    login(client, "ana")
    response = client.post("/order/new", data=VALID_FORM)
    assert response.status_code == 302
    with app.app_context():
        db = get_db()
        order = db.execute("SELECT * FROM orders").fetchone()
        user = db.execute("SELECT id FROM users WHERE username = ?", ("ana",)).fetchone()
        assert order is not None
        assert order["customer"] == "Ana"
        assert order["item"] == "Cortadito"
        assert order["quantity"] == 2
        assert order["total_cents"] == 550
        assert order["status"] == "received"
        assert order["user_id"] == user["id"]

def test_order_redirects_to_history(client):
    login(client, "ana")
    response = client.post("/order/new", data=VALID_FORM)
    assert response.status_code == 302
    assert response.location.endswith("/orders")
    history = client.get(response.location)
    assert history.status_code == 200
    assert b"received" in history.data
    assert b"$5.50" in history.data

def test_staff_can_open_kitchen(client):
    login(client, "staff")
    response = client.get("/kitchen")
    assert response.status_code == 200
    assert b"Kitchen Board" in response.data


# These edge-case drafts use the assignment's required marker.
# They are AI-assisted and must be reviewed by the student.
def order_count(app):
    with app.app_context():
        return get_db().execute("SELECT COUNT(*) FROM orders").fetchone()[0]

# EDGE CASE (mine): whitespace must not create a customer order.
def test_blank_name_rejected(app, client):
    login(client, "ana")
    response = client.post("/order/new", data={**VALID_FORM, "customer": "   "})
    assert response.status_code == 200
    assert b"Customer name is required." in response.data
    assert order_count(app) == 0

# EDGE CASE (mine): zero is below the minimum allowed quantity.
def test_zero_quantity_rejected(app, client):
    login(client, "ana")
    response = client.post("/order/new", data={**VALID_FORM, "quantity": "0"})
    assert response.status_code == 200
    assert b"Quantity must be between 1 and 20." in response.data
    assert order_count(app) == 0

# EDGE CASE (mine): a request can bypass the browser's maximum quantity.
def test_quantity_above_maximum_rejected(app, client):
    login(client, "ana")
    response = client.post("/order/new", data={**VALID_FORM, "quantity": "21"})
    assert response.status_code == 200
    assert b"Quantity must be between 1 and 20." in response.data
    assert order_count(app) == 0

# EDGE CASE (mine): a manually submitted sold-out item must be rejected.
def test_unavailable_item_rejected(app, client):
    with app.app_context():
        db = get_db()
        db.execute("UPDATE menu_items SET available = 0 WHERE id = 2")
        db.commit()
    login(client, "ana")
    response = client.post("/order/new", data=VALID_FORM)
    assert response.status_code == 200
    assert b"Choose an available item." in response.data
    assert order_count(app) == 0

# EDGE CASE (mine): hiding staff links does not prevent direct URL access.
def test_customer_cannot_open_kitchen(client):
    login(client, "ana")
    response = client.get("/kitchen")
    assert response.status_code == 403
    assert b"403 Forbidden" in response.data

# EDGE CASE (mine): ready orders cannot move backward to received.
def test_invalid_status_change_preserves_order(app, client):
    login(client, "ana")
    assert client.post("/order/new", data=VALID_FORM).status_code == 302
    with app.app_context():
        db = get_db()
        order_id = db.execute("SELECT id FROM orders").fetchone()["id"]
        db.execute("UPDATE orders SET status = ? WHERE id = ?", ("ready", order_id))
        db.commit()
    login(client, "staff")
    response = client.post(f"/orders/{order_id}/status", data={"status": "received"}, follow_redirects=True)
    assert response.status_code == 200
    assert b"Invalid status change. No changes saved." in response.data
    with app.app_context():
        status = get_db().execute("SELECT status FROM orders WHERE id = ?", (order_id,)).fetchone()["status"]
        assert status == "ready"

# EDGE CASE (mine): unauthenticated POSTs must not insert records.
def test_guest_cannot_submit_order(app, client):
    response = client.post("/order/new", data=VALID_FORM)
    assert response.status_code == 302
    assert response.location.endswith("/login")
    assert order_count(app) == 0

# EDGE CASE (mine): customers must not see another customer's order.
def test_customer_order_history_is_private(app, client):
    login(client, "ana")
    assert client.post("/order/new", data={**VALID_FORM, "customer": "AnaUniqueOrder"}).status_code == 302
    login(client, "bob")
    assert client.post("/order/new", data={**VALID_FORM, "customer": "BobUniqueOrder"}).status_code == 302
    response = client.get("/orders")
    assert response.status_code == 200
    assert b"BobUniqueOrder" in response.data
    assert b"AnaUniqueOrder" not in response.data
    assert order_count(app) == 2
