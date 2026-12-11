import sqlite3
import pandas as pd

SETUP = """
    CREATE TABLE IF NOT EXISTS products(
            id INTEGER PRIMARY KEY,
            name TEXT,
            category TEXT,
            price REAL,
            eggless INTEGER,
            stock INTEGER
        );
    CREATE TABLE IF NOT EXISTS orders (
    id INTEGER PRIMARY KEY AUTOINCREMENT, 
    product_id INTEGER,
    quantity INTEGER, 
    order_date TEXT DEFAULT (date('now'))
);
"""

def DBConnection(path:str, sheet):
    """Open the database, create tables, and
    insert every row of a pandas DataFrame into the products table."""
    conn = sqlite3.connect(path,check_same_thread=False)
    conn.executescript(SETUP)
    cols = list(sheet.columns)
    sql = (f"INSERT INTO products ({', '.join(cols)}) "
               f"VALUES ({', '.join('?' * len(cols))})")
    rows = sheet.astype(object).values.tolist() 
    conn.executemany(sql, rows)
    conn.commit()
    return conn

# Calling Functions
sheet_products = pd.read_excel("stock.xlsx",sheet_name="Sheet1")
path_id = ":memory:"

DB = DBConnection(path_id,sheet_products)