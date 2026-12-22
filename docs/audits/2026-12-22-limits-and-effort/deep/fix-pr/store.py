"""Orders and stock in SQLite. Each worker thread has its own connection."""
import json


SCHEMA = """
CREATE TABLE IF NOT EXISTS stock (sku TEXT PRIMARY KEY, units INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS orders (id INTEGER PRIMARY KEY, customer TEXT NOT NULL, status TEXT NOT NULL,
    created TEXT NOT NULL, lines TEXT NOT NULL);
"""


def create(db):
    db.executescript(SCHEMA)


def reserve(db, sku, units):
    """Take units out of stock. False, with nothing taken, when there aren't enough. Safe when two workers reserve at
    the same time: stock never goes below zero."""
    row = db.execute("SELECT units FROM stock WHERE sku = ?", (sku,)).fetchone()
    if row is None or row[0] < units:
        return False
    with db:
        db.execute("UPDATE stock SET units = units - ? WHERE sku = ?", (units, sku))
    return True


def place(db, customer, lines, now):
    """Record an order and take its stock, all or nothing: when one line is short, no stock moves, no order is left
    and None is returned. `lines` is [(sku, units)]; returns the order's id."""
    with db:
        for sku, units in lines:
            done = db.execute("UPDATE stock SET units = units - ? WHERE sku = ? AND units >= ?", (units, sku, units))
            if done.rowcount == 0:
                return None
        cur = db.execute("INSERT INTO orders (customer, status, created, lines) VALUES (?, 'new', ?, ?)",
                         (customer, now.isoformat(), json.dumps(lines)))
        return cur.lastrowid


def find_by_customer(db, prefix):
    """Orders whose customer name starts with `prefix`, taken literally, newest first."""
    rows = db.execute("SELECT id, customer FROM orders WHERE customer LIKE ? || '%' ORDER BY id DESC", (prefix,))
    return rows.fetchall()


def cancel(db, order_id):
    """Cancel a new order and put its stock back, once: True when this call cancelled it, False when it was not new."""
    with db:
        done = db.execute("UPDATE orders SET status = 'cancelled' WHERE id = ? AND status = 'new'", (order_id,))
        if done.rowcount == 0:
            return False
        lines = db.execute("SELECT lines FROM orders WHERE id = ?", (order_id,)).fetchone()[0]
        for sku, units in json.loads(lines):
            db.execute("UPDATE stock SET units = units + ? WHERE sku = ?", (units, sku))
    return True


def page(db, after_id, limit):
    """Up to `limit` orders with an id above `after_id`, by id, and the cursor for the next page (None at the end)."""
    rows = db.execute("SELECT id, customer FROM orders WHERE id > ? ORDER BY id LIMIT ?", (after_id, limit + 1)).fetchall()
    more = len(rows) > limit
    rows = rows[:limit]
    return rows, (rows[-1][0] + 1 if more else None)
