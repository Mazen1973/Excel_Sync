import os
import pandas as pd
from sqlalchemy import create_engine, text
from dotenv import load_dotenv

load_dotenv()

engine = create_engine(f"postgresql+psycopg2://{os.getenv('PG_USER', 'postgres')}:{os.getenv('PG_PASS', 'mazen_7777')}@{os.getenv('PG_HOST', 'localhost')}:{os.getenv('PG_PORT', '5432')}/{os.getenv('PG_DB', 'marketplace')}")
EXCEL_PATH = os.getenv("EXCEL_PATH", "Copy_of_Inventory.xlsm")

DDL = """
CREATE TABLE IF NOT EXISTS products (product_id TEXT PRIMARY KEY, product_name TEXT, created_at TIMESTAMP DEFAULT NOW());
CREATE TABLE IF NOT EXISTS orders (order_id TEXT PRIMARY KEY, subtotal NUMERIC(12,2), order_cost NUMERIC(12,2), supplier TEXT, status TEXT, date_ordered DATE);
CREATE TABLE IF NOT EXISTS inventory (inventory_id BIGSERIAL PRIMARY KEY, product_id TEXT NOT NULL REFERENCES products(product_id), order_id TEXT NOT NULL REFERENCES orders(order_id), quantity INTEGER NOT NULL, item_cost NUMERIC(12,2));
CREATE TABLE IF NOT EXISTS sales (sale_id BIGSERIAL PRIMARY KEY, product_id TEXT NOT NULL REFERENCES products(product_id), customer_name TEXT, quantity_sold INTEGER NOT NULL, sold_price NUMERIC(12,2), bought_price NUMERIC(12,2), profit NUMERIC(12,2), sold_at DATE);
CREATE TABLE IF NOT EXISTS __sync_log (id BIGSERIAL PRIMARY KEY, started_at TIMESTAMP NOT NULL DEFAULT NOW(), finished_at TIMESTAMP);
CREATE OR REPLACE VIEW sales_ranked AS SELECT s.*, ROW_NUMBER() OVER (ORDER BY COALESCE(s.sold_at, '1900-01-01') DESC, sale_id DESC) AS recent_rank FROM sales s;
CREATE OR REPLACE VIEW inventory_ranked AS SELECT i.*, ROW_NUMBER() OVER (ORDER BY inventory_id DESC) AS recent_rank FROM inventory i;
CREATE OR REPLACE VIEW product_stock AS WITH received AS (SELECT product_id, COALESCE(SUM(quantity),0) AS stock_received FROM inventory GROUP BY product_id), sold AS (SELECT product_id, COALESCE(SUM(quantity_sold),0) AS stock_sold FROM sales GROUP BY product_id), belonging AS (SELECT i.product_id, COALESCE(SUM(i.quantity),0) AS quantity_belonging FROM inventory i JOIN orders o ON o.order_id = i.order_id WHERE COALESCE(LOWER(o.status),'') NOT IN ('delivered','completed','received') GROUP BY i.product_id) SELECT p.product_id, p.product_name, COALESCE(r.stock_received,0) AS stock_received, COALESCE(s.stock_sold,0) AS stock_sold, COALESCE(b.quantity_belonging,0) AS quantity_belonging, COALESCE(r.stock_received,0) - COALESCE(s.stock_sold,0) AS stock_remaining FROM products p LEFT JOIN received r ON p.product_id = r.product_id LEFT JOIN sold s ON p.product_id = s.product_id LEFT JOIN belonging b ON p.product_id = b.product_id;
"""

def upsert_table(df, table, conn, conflict_col, update_cols=None):
    df.to_sql(f"_stg_{table}", conn, index=False, if_exists="replace")
    cols = ", ".join(df.columns)
    if update_cols is None:
        update_cols = [c for c in df.columns if c != conflict_col]
    updates = ", ".join([f"{c} = EXCLUDED.{c}" for c in update_cols])
    conn.execute(text(f"INSERT INTO {table} ({cols}) SELECT {cols} FROM _stg_{table} ON CONFLICT ({conflict_col}) DO UPDATE SET {updates}"))
    conn.execute(text(f"DROP TABLE _stg_{table}"))

def run():
    with engine.begin() as conn:
        conn.execute(text(DDL))
        conn.execute(text("INSERT INTO __sync_log DEFAULT VALUES"))

    sales_df = pd.read_excel(EXCEL_PATH, sheet_name="Marketplace Sales")
    orders_df = pd.read_excel(EXCEL_PATH, sheet_name="Marketplace Orders")

    sales_df = sales_df.rename(columns={"Product ID": "product_id", "Buyer": "customer_name", "Quantity": "quantity_sold", "Sold $": "sold_price", "Buy $": "bought_price", "Date Sold": "sold_at"})
    orders_df = orders_df.rename(columns={"Order ID": "order_id", "Subtotal": "subtotal", "Order Cost": "order_cost", "Supplier": "supplier", "Status": "status", "Date Ordered": "date_ordered", "Item ID": "product_id", "Product Name": "product_name", "Quantity Ordered": "quantity", "Unit Cost": "item_cost"})

    sales_df["profit"] = (sales_df["sold_price"].fillna(0) - sales_df["bought_price"].fillna(0)) * sales_df["quantity_sold"].fillna(0)
    sales_df = sales_df[["product_id", "customer_name", "quantity_sold", "sold_price", "bought_price", "profit", "sold_at"]].copy()
    sales_df["customer_name"] = sales_df["customer_name"].fillna("")

    orders_header = orders_df[["order_id", "subtotal", "order_cost", "supplier", "status", "date_ordered"]].drop_duplicates()
    products = orders_df[["product_id", "product_name"]].drop_duplicates(subset=["product_id"]).fillna({"product_name": "Unknown Product"})
    inventory_lines = orders_df[["product_id", "order_id", "quantity", "item_cost"]].dropna(subset=["order_id", "product_id"])

    with engine.begin() as conn:
        upsert_table(products, "products", conn, "product_id", ["product_name"])
        upsert_table(orders_header, "orders", conn, "order_id")
        inventory_lines.to_sql("inventory", conn, index=False, if_exists="append")

        missing = sales_df[["product_id"]].dropna().drop_duplicates()
        if not missing.empty:
            missing.to_sql("_stg_missing", conn, index=False, if_exists="replace")
            conn.execute(text("INSERT INTO products (product_id, product_name) SELECT product_id, 'Unknown Product' FROM _stg_missing WHERE product_id NOT IN (SELECT product_id FROM products)"))
            conn.execute(text("DROP TABLE _stg_missing"))

        sales_df.to_sql("sales", conn, index=False, if_exists="append")
        conn.execute(text("UPDATE __sync_log SET finished_at = NOW() WHERE id = (SELECT MAX(id) FROM __sync_log)"))

    print("ETL completed successfully.")

if __name__ == "__main__":
    run()
