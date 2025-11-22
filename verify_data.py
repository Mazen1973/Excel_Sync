import pandas as pd
from sqlalchemy import create_engine, text

engine = create_engine('postgresql+psycopg2://postgres:mazen_7777@localhost:5432/marketplace')

excel_sales = pd.read_excel('Copy_of_Inventory.xlsm', sheet_name='Marketplace Sales')
excel_orders = pd.read_excel('Copy_of_Inventory.xlsm', sheet_name='Marketplace Orders')

conn = engine.connect()
db_sales = conn.execute(text('SELECT COUNT(*) FROM sales')).scalar()
db_orders = conn.execute(text('SELECT COUNT(DISTINCT order_id) FROM orders')).scalar()
db_inventory = conn.execute(text('SELECT COUNT(*) FROM inventory')).scalar()

print(f'Excel Sales rows: {len(excel_sales)}, DB Sales: {db_sales}')
print(f'Excel Orders unique: {excel_orders["Order ID"].nunique()}, DB Orders: {db_orders}')
print(f'Excel Orders total rows: {len(excel_orders)}, DB Inventory: {db_inventory}')

orphaned = conn.execute(text('SELECT COUNT(*) FROM sales s LEFT JOIN products p ON s.product_id = p.product_id WHERE p.product_id IS NULL')).scalar()
print(f'Orphaned sales (missing products): {orphaned}')

conn.close()

