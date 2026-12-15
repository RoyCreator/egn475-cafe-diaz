"""Capture real before/after browser screenshots for Week 7.2.

Run from the repository root after installing Playwright and Chromium.
Only temporary databases and an extracted baseline are used.
"""
import io
import os
import secrets
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time
import urllib.request
import zipfile
from pathlib import Path

from playwright.sync_api import sync_playwright

BASELINE = "f309a6af6a886d7583eae061ca763be63e350117"
ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "week7-evidence"

BOOTSTRAP = """
from app import app
from db import get_db
from werkzeug.security import generate_password_hash
import sys
with app.app_context():
    db = get_db()
    db.executemany('INSERT INTO users(username,password_hash,role) VALUES (?,?,?)',
        [(n,generate_password_hash('DemoPass72!'),r) for n,r in
        [('demo-staff','staff'),('demo-customer','customer')]])
    db.commit()
app.run(host='127.0.0.1',port=int(sys.argv[1]),debug=False,use_reloader=False)
"""

def free_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]

def login(page, root, user):
    page.goto(root + "/login")
    page.locator("#username").fill(user)
    page.locator("#password").fill("DemoPass72!")
    page.locator('button[type=submit]').click()
    assert page.get_by_text(user + " (").is_visible()

def capture(browser, folder, database, label):
    port = free_port()
    root = f"http://127.0.0.1:{port}"
    env = {**os.environ, "CAFE_DATABASE": str(database),
           "SECRET_KEY": secrets.token_hex(32)}
    process = subprocess.Popen([sys.executable, "-c", BOOTSTRAP, str(port)],
                               cwd=folder, env=env)
    try:
        for _ in range(100):
            if process.poll() is not None:
                raise RuntimeError("Flask process exited")
            try:
                with urllib.request.urlopen(root, timeout=0.5):
                    break
            except OSError:
                time.sleep(0.1)
        else:
            raise RuntimeError("Flask did not start")
        page = browser.new_page(viewport={"width": 1280, "height": 900})
        login(page, root, "demo-staff")
        page.goto(root + "/items/2/edit")
        page.locator('input[name="price"]').fill("1.005")
        page.get_by_role("button", name="Save item").click()
        if label == "after":
            assert page.get_by_text("Price must have no more than two decimal places.").is_visible()
        else:
            assert page.get_by_text("Item updated.").is_visible()
        page.screenshot(path=str(OUTPUT / f"bug3-price-{label}.png"), full_page=True)
        page.close()
        with sqlite3.connect(database) as db:
            db.execute("UPDATE menu_items SET available=0")
        page = browser.new_page(viewport={"width": 1280, "height": 900})
        login(page, root, "demo-customer")
        page.goto(root + "/order/new")
        if label == "after":
            assert page.get_by_text("No menu items are available for ordering right now.").is_visible()
        else:
            assert page.locator("#menu-item").count() == 1
        page.screenshot(path=str(OUTPUT / f"bug4-soldout-{label}.png"), full_page=True)
        page.close()
    finally:
        process.terminate()
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()

def main():
    OUTPUT.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory() as temp:
        temp = Path(temp)
        baseline = temp / "baseline"
        baseline.mkdir()
        archive = subprocess.check_output(["git", "archive", "--format=zip", BASELINE], cwd=ROOT)
        with zipfile.ZipFile(io.BytesIO(archive)) as z:
            z.extractall(baseline)
        with sync_playwright() as p:
            browser = p.chromium.launch()
            capture(browser, baseline, temp / "before.sqlite", "before")
            capture(browser, ROOT, temp / "after.sqlite", "after")
            browser.close()
    print("Four screenshots saved to", OUTPUT)

if __name__ == "__main__":
    main()
