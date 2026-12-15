# Café Calle Ocho | EGN 475

A Flask and SQLite prototype for Cuban café pickup ordering, order tracking, and menu administration.

**Student:** Roy Diaz · **Course:** EGN 475 · **Option A:** Café Calle Ocho, Little Havana, Miami

**Live demo:** [https://roydiaz18.pythonanywhere.com](https://roydiaz18.pythonanywhere.com) — homepage confirmed loading after server setup.

## Target users and problem

This hypothetical café prototype helps customers order coffee and food for pickup without waiting in line. Kitchen staff can see incoming orders and update their status, and authorized staff can maintain the menu. It is a classroom demonstration, not a real ordering or payment service.

## Features

- Public menu and item detail pages with realistic prices.
- Customer registration, hashed passwords, login/logout and role-based route protection.
- Pickup ordering with quantities, price preview, server-side validation and duplicate-submission protection.
- Private customer order history with order status.
- Staff kitchen board: received → preparing → ready → picked up.
- Staff menu administration with create, edit and safe deletion.
- SQLite persistence, responsive Pico CSS layout, and pytest coverage.

## Screenshots

Captured from the deployed classroom prototype using the customer and staff demo accounts.

### Customer menu

![Customer menu showing six seeded café items](docs/screenshots/menu.png)

### Pickup order

![Pickup order form with quantity and estimated total](docs/screenshots/order.png)

### Kitchen board

![Staff kitchen board showing a ready order and pickup action](docs/screenshots/kitchen.png)

### Menu administration

![Staff menu administration with item management controls](docs/screenshots/admin.png)

## Run locally

Python 3.12 recommended.

```bash
git clone https://github.com/RoyCreator/egn475-cafe-diaz.git
cd egn475-cafe-diaz
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
flask --app app seed-demo
python -m flask --app app run --port 5002
```

Open http://127.0.0.1:5002. The database is initialized automatically in `instance/egn475.sqlite` with six sample menu items. The non-destructive `seed-demo` command adds both demo accounts. For a new empty database only, `flask --app app init-db` resets all data and prompts for a separate staff password; run `seed-demo` afterward. Do not run init-db on a database you want to keep. Older local databases remain in their original location; back them up before migrating.

Run the tests: `python -m pytest -v`. Week 8 local verification: 33 tests passed in 7.44 seconds (including three deployment checks).

## Demo accounts

These credentials are deliberately public, for synthetic classroom data only. Do not reuse them elsewhere or put real names, contact information, or payment data into this public demo.

| Role | Username | Test password |
|---|---|---|
| Customer | demo-customer | CafeDemoCustomer81! |
| Staff | demo-staff | CafeDemoStaff81! |

Anyone with the staff demo credentials can modify demonstration menu items and orders. Disable shared staff access before any real business use.

## PythonAnywhere deployment

Use Manual configuration with Python 3.12 and a virtualenv named `egn475-venv`. Clone this repository, install requirements, and run `flask --app app seed-demo`. For a new database, `init-db` can be run first. Set the Web tab source directory to the clone, virtualenv to its absolute path, and static mapping `/static/` to the repository's `static` directory.

The server-only WSGI file must set `SECRET_KEY` to a strong private value and `CAFE_DEPLOYED=1` before importing `from app import app as application`. Enable HTTPS. Do not commit the WSGI secret, environment files, or database.

After creating a demo order, capture README images from a local terminal:

```bash
python -m pip install playwright
python -m playwright install chromium
python scripts/capture_week8.py https://roydiaz18.pythonanywhere.com
git add docs/screenshots
git commit -m "Add live prototype screenshots"
git push origin main
```

## AI use

Earlier project work used AI assistance for design prompts, Flask code, usability improvements, and automated test drafts. ChatGPT assisted with the Week 8 configuration, documentation and deployment checks; the student must review and verify each change. The deployed homepage and local pytest results have been verified; submitted live screenshots show both demo roles and a ready order; physical-phone testing and outside-tester feedback remain to be documented. The original project planning record is available in Git history.

## Known limitations and next steps

- Single-item orders; no real payments, delivery, loyalty program or push notifications.
- Public shared demo staff account and synthetic data only.
- SQLite is suitable for this small prototype, not high-traffic production use.
- Add CSRF protection, rate limiting, private staff credentials, production monitoring and backups before real business use.
- Confirm responsive operation on a physical phone and collect an outside tester's feedback.
- Keep the free web app active using the renewal date displayed on PythonAnywhere.

