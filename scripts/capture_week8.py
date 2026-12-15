"""Capture four README screenshots from an already-running demo site.

Usage: python scripts/capture_week8.py https://YOURDOMAIN.pythonanywhere.com
Use only the classroom demo site. Does not create or modify orders.
"""
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "docs" / "screenshots"

def sign_in(page, root, username, password, role):
    page.goto(root + "/login")
    page.locator("#username").fill(username)
    page.locator("#password").fill(password)
    page.locator("button[type=submit]").click()
    assert page.get_by_text(f"{username} ({role})", exact=True).is_visible()

def main():
    if len(sys.argv) != 2:
        raise SystemExit("Usage: python scripts/capture_week8.py https://YOURDOMAIN")
    root = sys.argv[1].rstrip("/")
    OUTPUT.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch()
        customer = browser.new_page(viewport={"width":1280,"height":900})
        sign_in(customer, root, "demo-customer", "CafeDemoCustomer81!", "customer")
        for route, name, heading in [
            ("/menu", "menu.png", "Our Menu"),
            ("/order/new", "order.png", "Place a pickup order"),
        ]:
            assert customer.goto(root + route).status == 200
            assert customer.get_by_role("heading", name=heading).is_visible()
            customer.screenshot(path=str(OUTPUT / name), full_page=True)
        staff = browser.new_page(viewport={"width":1280,"height":900})
        sign_in(staff, root, "demo-staff", "CafeDemoStaff81!", "staff")
        assert staff.goto(root + "/kitchen").status == 200
        assert staff.locator("form[action*='/status'] button").count() > 0, "Place a demo order first so the kitchen has a status button."
        staff.screenshot(path=str(OUTPUT / "kitchen.png"), full_page=True)
        assert staff.goto(root + "/admin").status == 200
        staff.screenshot(path=str(OUTPUT / "admin.png"), full_page=True)
        browser.close()
    print("Four screenshots saved in", OUTPUT)

if __name__ == "__main__":
    main()
