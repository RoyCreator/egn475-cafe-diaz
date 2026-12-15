"""Capture real browser evidence in an isolated demo database."""
import os
import tempfile
import threading
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from playwright.sync_api import sync_playwright

with tempfile.TemporaryDirectory() as tmp:
    os.environ['CAFE_DATABASE'] = str(Path(tmp) / 'evidence.db')
    from app import app
    from db import get_db
    from werkzeug.serving import make_server
    result = app.test_cli_runner().invoke(args=['init-db', '--staff-password', 'demo-staff-123'])
    if result.exit_code:
        raise RuntimeError(result.output) from result.exception
    subprocess.run([sys.executable, '-m', 'unittest', 'discover', '-s', 'tests', '-v'], check=True)
    server = make_server('127.0.0.1', 0, app)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    root = f'http://127.0.0.1:{server.server_port}'
    output = Path('week6-evidence')
    output.mkdir(exist_ok=True)
    captures = []
    def shot(page, name, label):
        path = output / (name + '.png')
        page.screenshot(path=str(path), full_page=True)
        captures.append((path, label))
    def login(page, name, password):
        page.goto(root + '/login')
        page.locator('#username').fill(name)
        page.locator('#password').fill(password)
        page.locator('button[type=submit]').click()
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            guest = browser.new_page(viewport={'width': 1280, 'height': 800})
            guest.goto(root + '/register')
            shot(guest, '01-register', 'Customer registration form')
            guest.locator('#username').fill('demo-customer')
            guest.locator('#password').fill('demo-customer-123')
            guest.locator('button[type=submit]').click()
            login(guest, 'demo-customer', 'incorrect')
            assert guest.get_by_text('Invalid username or password.').is_visible()
            shot(guest, '02-wrong-password', 'Wrong password: generic error message')
            guest.goto(root + '/kitchen')
            assert guest.url.endswith('/login')
            shot(guest, '03-guest-redirect', 'Guest redirected from kitchen to login')
            login(guest, 'demo-customer', 'demo-customer-123')
            assert guest.get_by_text('demo-customer (customer)').is_visible()
            shot(guest, '04-customer-menu', 'Customer navigation')
            assert guest.goto(root + '/kitchen').status == 403
            shot(guest, '05-forbidden', 'Customer accessing kitchen: HTTP 403')
            assert guest.goto(root + '/does-not-exist').status == 404
            shot(guest, '06-not-found', 'Custom HTTP 404')
            staff = browser.new_page(viewport={'width': 1280, 'height': 800})
            login(staff, 'staff', 'demo-staff-123')
            assert staff.get_by_text('staff (staff)').is_visible()
            shot(staff, '07-staff-menu', 'Staff navigation')
            mobile = browser.new_page(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True)
            for route in ['/', '/menu', '/register', '/login']:
                assert mobile.goto(root + route).status == 200
            login(mobile, 'staff', 'demo-staff-123')
            for route in ['/orders', '/order/new', '/kitchen', '/admin', '/items/new', '/items/1/edit']:
                assert mobile.goto(root + route).status == 200
            shot(mobile, '08-mobile', 'Phone-sized staff menu')
            browser.close()
        with app.app_context():
            hashes = get_db().execute('SELECT username, role, password_hash FROM users').fetchall()
            assert all(row['password_hash'].startswith('scrypt:') for row in hashes)
            (output / 'hash-check.txt').write_text('\n'.join(row['username'] + ': ' + row['role'] + ' - scrypt: [hash omitted]' for row in hashes))
        from reportlab.pdfgen import canvas
        from reportlab.lib.utils import ImageReader
        appendix = output / 'screenshots.pdf'
        c = canvas.Canvas(str(appendix), pagesize=(612, 792))
        for path, label in captures:
            c.setFont('Helvetica-Bold', 15)
            c.drawString(45, 750, label)
            im = ImageReader(str(path))
            w, h = im.getSize()
            scale = min(522/w, 670/h)
            c.drawImage(im, (612-w*scale)/2, 720-h*scale, w*scale, h*scale)
            c.showPage()
        c.setFont('Helvetica-Bold', 15)
        c.drawString(45, 750, 'Automated verification')
        c.setFont('Helvetica', 11)
        c.drawString(45, 720, 'All assertions in the access test suite passed.')
        c.drawString(45, 700, 'All demo account password hashes start with scrypt:.')
        c.save()
        if len(sys.argv) > 1:
            from pypdf import PdfReader, PdfWriter
            report = Path(sys.argv[1])
            writer = PdfWriter()
            writer.append(str(report))
            writer.append(str(appendix))
            final = output / 'EGN475_W6A1_DiazRoy.pdf'
            with final.open('wb') as f:
                writer.write(f)
            print('Completed report:', final)
        else:
            print('Screenshots saved to', output)
    finally:
        server.shutdown()
