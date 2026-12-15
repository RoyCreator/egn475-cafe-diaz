"""Run an isolated, repeatable Week 6.2 usability-test session.

Stop with Ctrl+C after each tester; rerun and use a fresh private browser
window for the next tester. No changes are made to the working cafe.db.
"""
import os
import secrets
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

def main():
    with tempfile.TemporaryDirectory(prefix="cafe-usability-") as folder:
        os.environ["CAFE_DATABASE"] = str(Path(folder) / "session.db")
        os.environ["SECRET_KEY"] = secrets.token_hex(32)
        from app import app
        from db import get_db
        from werkzeug.security import generate_password_hash

        with app.app_context():
            db = get_db()
            customer = db.execute(
                "INSERT INTO users(username,password_hash,role) VALUES (?,?,?)",
                ("demo-customer", generate_password_hash("DemoCustomer62!"), "customer"),
            ).lastrowid
            db.execute(
                "INSERT INTO users(username,password_hash,role) VALUES (?,?,?)",
                ("demo-staff", generate_password_hash("DemoStaff62!"), "staff"),
            )
            db.execute(
                "INSERT INTO menu_items(name,category,price_cents) VALUES (?,?,?)",
                ("Pastelito", "Pastries", 250),
            )
            for name, status in (("Cortadito", "received"), ("Colada", "preparing")):
                item = db.execute("SELECT * FROM menu_items WHERE name = ?", (name,)).fetchone()
                db.execute(
                    """INSERT INTO orders(customer,item_id,item,quantity,total_cents,status,user_id)
                       VALUES (?,?,?,?,?,?,?)""",
                    ("Demo Customer", item["id"], name, 1, item["price_cents"], status, customer),
                )
            db.commit()

        print("Open http://127.0.0.1:5001 in a fresh private browser window.")
        print("Test-only customer: demo-customer / DemoCustomer62!")
        print("Test-only staff: demo-staff / DemoStaff62!")
        print("Task 1: register a NEW account (not the existing demo customer).")
        print("Task 3: oldest sample order is #1; it begins as received.")
        print("Task 4: Pastelito starts at $2.50.")
        print("Stop with Ctrl+C to discard this session's sample data.")
        app.run(host="127.0.0.1", port=5001, debug=False, use_reloader=False)

if __name__ == "__main__":
    main()
