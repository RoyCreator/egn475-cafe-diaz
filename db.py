import sqlite3
from flask import g
from pathlib import Path

def get_db():
    if 'db' not in g:
        g.db = sqlite3.connect(Path(__file__).with_name('cafe.db'))
        g.db.row_factory = sqlite3.Row
        g.db.execute('PRAGMA foreign_keys = ON')
    return g.db

def close_db(error=None):
    db = g.pop('db', None)
    if db is not None:
        db.close()

def init_db():
    db = get_db()
    db.executescript("""
    CREATE TABLE IF NOT EXISTS menu_items (
      id INTEGER PRIMARY KEY, name TEXT NOT NULL, category TEXT NOT NULL,
      price_cents INTEGER NOT NULL, available INTEGER NOT NULL DEFAULT 1);
    CREATE TABLE IF NOT EXISTS orders (
      id INTEGER PRIMARY KEY, customer TEXT NOT NULL, item_id INTEGER NOT NULL REFERENCES menu_items(id),
      item TEXT NOT NULL, quantity INTEGER NOT NULL, total_cents INTEGER NOT NULL,
      status TEXT NOT NULL DEFAULT 'received');
    CREATE TABLE IF NOT EXISTS initialized (id INTEGER PRIMARY KEY);
    """)
    if not db.execute('SELECT id FROM initialized').fetchone():
        db.executemany('INSERT INTO menu_items(name, category, price_cents) VALUES (?, ?, ?)', [
            ('Café con Leche','Coffee',350), ('Cortadito','Coffee',275),
            ('Colada','Coffee',300), ('Cuban Sandwich','Food',950),
            ('Guava Pastry','Pastries',325), ('Ham Croquette','Food',225)])
        db.execute('INSERT INTO initialized VALUES (1)')
        db.commit()
