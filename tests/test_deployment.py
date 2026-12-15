from pathlib import Path

from conftest import login
from db import get_db


def test_deployment_database_is_absolute_and_isolated(app, tmp_path):
    assert Path(app.config["DATABASE"]).is_absolute()
    assert Path(app.config["DATABASE"]).parent == tmp_path


def test_static_stylesheet_served(client):
    response = client.get("/static/site.css")
    assert response.status_code == 200
    assert b"table-scroll" in response.data


def test_demo_seed_is_repeatable_without_deleting_orders(app, client):
    login(client, "ana")
    assert client.post("/order/new", data={
        "customer": "Demo order", "item_id": "2", "quantity": "2"
    }).status_code == 302
    runner = app.test_cli_runner()
    for _ in range(2):
        result = runner.invoke(args=["seed-demo"])
        assert result.exit_code == 0, result.output
    with app.app_context():
        db = get_db()
        assert db.execute("SELECT COUNT(*) FROM orders").fetchone()[0] == 1
        roles = dict(db.execute("SELECT username, role FROM users WHERE username LIKE 'demo-%'").fetchall())
        assert roles == {"demo-customer": "customer", "demo-staff": "staff"}
    login(client, "demo-customer", "CafeDemoCustomer81!")
    assert client.get("/kitchen").status_code == 403
    login(client, "demo-staff", "CafeDemoStaff81!")
    assert client.get("/kitchen").status_code == 200
