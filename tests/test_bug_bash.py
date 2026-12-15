import re

import pytest
from conftest import login
from db import get_db

VALID = {"customer": "Ana", "item_id": "2", "quantity": "2"}

def count_orders(app):
    with app.app_context():
        return get_db().execute("SELECT COUNT(*) FROM orders").fetchone()[0]

def token_from_form(client):
    page = client.get("/order/new")
    assert page.status_code == 200
    match = re.search(rb'name="submission_token" value="([^"]+)"', page.data)
    assert match, "Order form must contain a submission token"
    return match.group(1).decode()

def test_bug1_oversized_customer_name(app, client):
    login(client, "ana")
    response = client.post("/order/new", data={**VALID, "customer": "A" * 500})
    assert response.status_code == 200
    assert b"Customer name must be at most 80 characters." in response.data
    assert count_orders(app) == 0

def test_bug2_duplicate_submission_is_saved_once(app, client):
    login(client, "ana")
    token = token_from_form(client)
    data = {**VALID, "submission_token": token}
    assert client.post("/order/new", data=data).status_code == 302
    duplicate = client.post("/order/new", data=data, follow_redirects=True)
    assert duplicate.status_code == 200
    assert b"No duplicate was created." in duplicate.data
    assert count_orders(app) == 1

def test_bug2_distinct_forms_can_create_distinct_orders(app, client):
    login(client, "ana")
    for _ in range(2):
        data = {**VALID, "submission_token": token_from_form(client)}
        assert client.post("/order/new", data=data).status_code == 302
    assert count_orders(app) == 2

def test_bug3_fractional_cent_price_rejected(app, client):
    login(client, "staff")
    response = client.post("/items/2/edit", data={"name": "Cortadito", "category": "Coffee", "price": "1.005"})
    assert response.status_code == 200
    assert b"Price must have no more than two decimal places." in response.data
    with app.app_context():
        assert get_db().execute("SELECT price_cents FROM menu_items WHERE id=2").fetchone()[0] == 275

def test_bug3_valid_price_is_saved_exactly(app, client):
    login(client, "staff")
    response = client.post("/items/2/edit", data={"name": "Cortadito", "category": "Coffee", "price": "1.75"})
    assert response.status_code == 302
    with app.app_context():
        assert get_db().execute("SELECT price_cents FROM menu_items WHERE id=2").fetchone()[0] == 175

def test_bug4_empty_menu_explains_unavailability(app, client):
    with app.app_context():
        db = get_db()
        db.execute("UPDATE menu_items SET available=0")
        db.commit()
    login(client, "ana")
    response = client.get("/order/new")
    assert response.status_code == 200
    assert b"No menu items are available for ordering right now." in response.data
    assert b'id="quantity"' not in response.data

@pytest.mark.parametrize("quantity", ["", "-1", "two"])
def test_invalid_quantities_do_not_save(app, client, quantity):
    login(client, "ana")
    response = client.post("/order/new", data={**VALID, "quantity": quantity})
    assert response.status_code == 200
    assert count_orders(app) == 0

def test_skip_status_is_rejected(app, client):
    login(client, "ana")
    assert client.post("/order/new", data=VALID).status_code == 302
    login(client, "staff")
    response = client.post("/orders/1/status", data={"status": "picked up"}, follow_redirects=True)
    assert b"Invalid status change." in response.data
    with app.app_context():
        assert get_db().execute("SELECT status FROM orders WHERE id=1").fetchone()[0] == "received"

def test_logout_blocks_stale_form(app, client):
    login(client, "ana")
    data = {**VALID, "submission_token": token_from_form(client)}
    client.post("/logout")
    response = client.post("/order/new", data=data)
    assert response.status_code == 302 and response.location.endswith("/login")
    assert count_orders(app) == 0

def test_refresh_order_history_does_not_duplicate(app, client):
    login(client, "ana")
    response = client.post("/order/new", data={**VALID, "submission_token": token_from_form(client)})
    assert response.status_code == 302
    for _ in range(2):
        assert client.get(response.location).status_code == 200
    assert count_orders(app) == 1

def test_deleted_menu_item_old_link_returns_404(client):
    login(client, "staff")
    assert client.post("/items/2/delete").status_code == 302
    assert client.get("/menu/2").status_code == 404

def test_html_customer_name_is_escaped(app, client):
    login(client, "ana")
    assert client.post("/order/new", data={**VALID, "customer": "<b>hello</b>"}).status_code == 302
    page = client.get("/orders")
    assert b"&lt;b&gt;hello&lt;/b&gt;" in page.data
    assert b"<b>hello</b>" not in page.data
