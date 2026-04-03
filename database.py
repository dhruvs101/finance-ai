import sqlite3
from contextlib import contextmanager

DB_PATH = "financial.db"

@contextmanager
def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row  # allows dict-like access
    try:
        yield conn
    finally:
        conn.close()
