from app.core.database import execute_query
import os

print("Applying migration 022...")
try:
    with open('app/migrations/022_fix_order_customer_fk.sql', 'r') as f:
        sql = f.read()
    execute_query(sql)
    print("Migration 022 applied successfully.")
except Exception as e:
    print(f"Error applying migration 022: {e}")
