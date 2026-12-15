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
