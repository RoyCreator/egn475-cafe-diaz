import os
import sqlite3
import secrets
from functools import wraps
from pathlib import Path
from werkzeug.security import generate_password_hash, check_password_hash
from flask import Flask, render_template, abort, request, redirect, url_for, flash, g, session
from db import get_db, close_db, init_db, init_db_command, seed_demo_command
from validation import validate_item, CATEGORIES, parse_price_cents

app = Flask(__name__)
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'dev')
deployed = os.environ.get('CAFE_DEPLOYED') == '1'
if deployed and (len(app.config['SECRET_KEY']) < 32 or app.config['SECRET_KEY'] == 'dev'):
    raise RuntimeError('Set a strong SECRET_KEY in the server WSGI configuration.')
app.config.update(SESSION_COOKIE_SECURE=deployed, SESSION_COOKIE_HTTPONLY=True,
                  SESSION_COOKIE_SAMESITE='Lax')
os.makedirs(app.instance_path, exist_ok=True)
app.config['DATABASE'] = os.path.abspath(os.environ.get(
    'CAFE_DATABASE', os.path.join(app.instance_path, 'egn475.sqlite')))
app.cli.add_command(init_db_command)
app.cli.add_command(seed_demo_command)
app.teardown_appcontext(close_db)
with app.app_context():
    init_db()


@app.before_request
def load_logged_in_user():
    user_id = session.get('user_id')
    g.user = None if user_id is None else get_db().execute(
        'SELECT * FROM users WHERE id = ?', (user_id,)).fetchone()

def login_required(view):
    @wraps(view)
    def wrapped_view(*args, **kwargs):
        if g.user is None:
            return redirect(url_for('login'))
        return view(*args, **kwargs)
    return wrapped_view

def staff_required(view):
    @wraps(view)
    def wrapped_view(*args, **kwargs):
        if g.user is None or g.user['role'] != 'staff':
            abort(403)
        return view(*args, **kwargs)
    return wrapped_view

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')
        if not username or len(username) > 80:
            flash('Enter a username between 1 and 80 characters.')
        elif len(password) < 8:
            flash('Password must be at least 8 characters.')
        else:
            db = get_db()
            try:
                db.execute('INSERT INTO users (username, password_hash, role) VALUES (?, ?, ?)',
                           (username, generate_password_hash(password), 'customer'))
                db.commit()
            except sqlite3.IntegrityError:
                db.rollback()
                flash('That username is taken')
            else:
                flash('Account created. Please log in.')
                return redirect(url_for('login'))
    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')
        user = get_db().execute('SELECT * FROM users WHERE username = ?', (username,)).fetchone()
        if user is not None and check_password_hash(user['password_hash'], password):
            session.clear()
            session['user_id'] = user['id']
            return redirect(url_for('home'))
        flash('Invalid username or password.')
    return render_template('login.html')

@app.route('/logout', methods=['POST'])
def logout():
    session.clear()
    return redirect(url_for('home'))

@app.errorhandler(403)
def forbidden(error):
    return render_template('403.html'), 403


NEXT_STATUS = {'received': 'preparing', 'preparing': 'ready', 'ready': 'picked up'}

@app.route('/')
def home():
    return render_template('index.html')

@app.route('/about')
def about():
    return 'Café Calle Ocho serves Cuban coffee and pastries in Miami.'

@app.route('/menu')
def menu():
    return render_template('menu.html', items=get_db().execute('SELECT * FROM menu_items WHERE available = 1').fetchall())

def find_item(item_id):
    item = get_db().execute('SELECT * FROM menu_items WHERE id = ?', (item_id,)).fetchone()
    if item is None:
        abort(404)
    return item

@app.route('/menu/<int:item_id>')
def item_detail(item_id):
    item = find_item(item_id)
    if not item['available']:
        abort(404)
    return render_template('item.html', item=item)

@app.errorhandler(404)
def page_not_found(error):
    return render_template('404.html'), 404

@app.route('/admin')
@login_required
@staff_required
def admin():
    return render_template('menu_admin.html', items=get_db().execute('SELECT * FROM menu_items ORDER BY id').fetchall())

def item_form(item_id=None):
    existing = find_item(item_id) if item_id is not None else None
    item = dict(existing) if existing else {'name': '', 'category': '', 'price': ''}
    if existing:
        item['price'] = format(existing['price_cents'] / 100, '.2f')
    errors = []
    if request.method == 'POST':
        item = request.form
        errors = validate_item(item)
        if not errors:
            values = (item['name'].strip(), item['category'], parse_price_cents(item['price']))
            db = get_db()
            if existing:
                db.execute('UPDATE menu_items SET name = ?, category = ?, price_cents = ? WHERE id = ?', (*values, item_id))
            else:
                db.execute('INSERT INTO menu_items(name, category, price_cents) VALUES (?, ?, ?)', values)
            db.commit()
            flash('Item updated.' if existing else 'Item created.')
            return redirect(url_for('admin'))
    return render_template('item_form.html', item=item, errors=errors, categories=CATEGORIES, heading='Edit menu item' if existing else 'Create menu item')

@app.route('/items/new', methods=['GET', 'POST'])
@login_required
@staff_required
def create_item():
    return item_form()

@app.route('/items/<int:item_id>/edit', methods=['GET', 'POST'])
@login_required
@staff_required
def edit_item(item_id):
    return item_form(item_id)

@app.route('/items/<int:item_id>/delete', methods=['POST'])
@login_required
@staff_required
def delete_item(item_id):
    find_item(item_id)
    db = get_db()
    if db.execute('SELECT id FROM orders WHERE item_id = ?', (item_id,)).fetchone():
        db.execute('UPDATE menu_items SET available = 0 WHERE id = ?', (item_id,))
        flash('Item marked unavailable to preserve order history.')
    else:
        db.execute('DELETE FROM menu_items WHERE id = ?', (item_id,))
        flash('Item deleted.')
    db.commit()
    return redirect(url_for('admin'))

@app.route('/order/new', methods=['GET', 'POST'])
@login_required
def new_order():
    db = get_db()
    items = db.execute('SELECT * FROM menu_items WHERE available = 1').fetchall()
    errors = []
    form = request.form
    submission_token = form.get('submission_token') or None
    if request.method == 'POST':
        quantity = form.get('quantity', type=int)
        customer = form.get('customer', '').strip()
        item = db.execute('SELECT * FROM menu_items WHERE id = ? AND available = 1', (form.get('item_id', type=int),)).fetchone()
        if not customer:
            errors.append('Customer name is required.')
        elif len(customer) > 80:
            errors.append('Customer name must be at most 80 characters.')
        if quantity is None or not 1 <= quantity <= 20:
            errors.append('Quantity must be between 1 and 20.')
        if item is None:
            errors.append('Choose an available item.')
        if not errors:
            cursor = db.execute(
                'INSERT INTO orders(customer, item_id, item, quantity, total_cents, user_id, submission_token) '
                'VALUES (?, ?, ?, ?, ?, ?, ?) ON CONFLICT(user_id, submission_token) DO NOTHING',
                (customer, item['id'], item['name'], quantity, quantity * item['price_cents'],
                 g.user['id'], submission_token))
            db.commit()
            if cursor.rowcount:
                flash(f'Order #{cursor.lastrowid} received.')
            else:
                flash('This order was already submitted. No duplicate was created.')
            return redirect(url_for('orders'))
    return render_template('order.html', items=items, errors=errors, form=form, submission_token=submission_token or secrets.token_urlsafe(24))

@app.route('/kitchen')
@login_required
@staff_required
def kitchen():
    return render_template('kitchen.html', orders=get_db().execute('SELECT * FROM orders ORDER BY id ASC').fetchall(), next_status=NEXT_STATUS)

@app.route('/orders/<int:order_id>/status', methods=['POST'])
@login_required
@staff_required
def change_status(order_id):
    db = get_db()
    order = db.execute('SELECT * FROM orders WHERE id = ?', (order_id,)).fetchone()
    if order is None:
        abort(404)
    target = request.form.get('status')
    if not target or NEXT_STATUS.get(order['status']) != target:
        flash('Invalid status change. No changes saved.')
    else:
        result = db.execute('UPDATE orders SET status = ? WHERE id = ? AND status = ?', (target, order_id, order['status']))
        db.commit()
        flash('Status updated.' if result.rowcount else 'Order status changed in another tab.')
    return redirect(url_for('kitchen'))

@app.route('/orders')
@login_required
def orders():
    return render_template('orders.html', orders=get_db().execute('SELECT * FROM orders WHERE user_id = ? ORDER BY id DESC', (g.user['id'],)).fetchall())

if __name__ == '__main__':
    app.run(debug=True)
