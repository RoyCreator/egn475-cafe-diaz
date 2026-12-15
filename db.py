import sqlite3
from pathlib import Path

import click
from flask import g, current_app
from flask.cli import with_appcontext
from werkzeug.security import generate_password_hash

def get_db():
    if 'db' not in g:
        g.db = sqlite3.connect(current_app.config['DATABASE'])
        g.db.row_factory = sqlite3.Row
        g.db.execute('PRAGMA foreign_keys = ON')
    return g.db

def close_db(error=None):
    db = g.pop('db', None)
    if db is not None:
        db.close()

def init_db():
    db = get_db()
    db.executescript(Path(__file__).with_name('schema.sql').read_text())
    # Preserve Week 5 data on normal startup. Old orders remain staff-visible.
    if 'user_id' not in [row['name'] for row in db.execute('PRAGMA table_info(orders)')]:
        db.execute('ALTER TABLE orders ADD COLUMN user_id INTEGER REFERENCES users(id)')
    if 'submission_token' not in [row['name'] for row in db.execute('PRAGMA table_info(orders)')]:
        db.execute('ALTER TABLE orders ADD COLUMN submission_token TEXT')
    db.execute('CREATE UNIQUE INDEX IF NOT EXISTS unique_order_submission ON orders(user_id, submission_token)')
    if not db.execute('SELECT id FROM initialized').fetchone():
        db.executemany('INSERT INTO menu_items(name, category, price_cents) VALUES (?, ?, ?)', [
            ('Café con Leche','Coffee',350), ('Cortadito','Coffee',275),
            ('Colada','Coffee',300), ('Cuban Sandwich','Food',950),
            ('Guava Pastry','Pastries',325), ('Ham Croquette','Food',225)])
        db.execute('INSERT INTO initialized VALUES (1)')
    db.commit()

@click.command('init-db')
@click.option('--staff-password', prompt=True, hide_input=True, confirmation_prompt=True)
@with_appcontext
def init_db_command(staff_password):
    if len(staff_password) < 8:
        raise click.ClickException('Staff password must be at least 8 characters.')
    db = get_db()
    db.executescript('DROP TABLE IF EXISTS orders; DROP TABLE IF EXISTS menu_items; DROP TABLE IF EXISTS users; DROP TABLE IF EXISTS initialized;')
    init_db()
    db.execute('INSERT INTO users (username, password_hash, role) VALUES (?, ?, ?)',
               ('staff', generate_password_hash(staff_password), 'staff'))
    db.commit()
    click.echo('Initialized database and staff account (username: staff).')


@click.command('seed-demo')
@with_appcontext
def seed_demo_command():
    """Add classroom demonstration accounts without deleting existing data."""
    init_db()
    db = get_db()
    # These are deliberately public, test-only credentials.
    for username, password, role in (
        ('demo-customer', 'CafeDemoCustomer81!', 'customer'),
        ('demo-staff', 'CafeDemoStaff81!', 'staff'),
    ):
        existing = db.execute('SELECT role FROM users WHERE username = ?', (username,)).fetchone()
        if existing is not None and existing['role'] != role:
            raise click.ClickException(f'Account {username} already exists with another role.')
        db.execute(
            'INSERT INTO users(username, password_hash, role) VALUES (?, ?, ?) '
            'ON CONFLICT(username) DO NOTHING',
            (username, generate_password_hash(password), role))
    db.commit()
    click.echo('Demo accounts available (existing passwords were not changed).')
    click.echo('Use this database only for synthetic classroom demonstration data.')
