import os
import sys
from dotenv import load_dotenv

sys.path.append(os.getcwd())

from app.core.database import execute_query

def run_migration():
    migration_file = 'app/migrations/021_add_supplier_dealer_to_orders.sql'
    print(f"Running migration: {migration_file}")
    
    with open(migration_file, 'r', encoding='utf-8') as f:
        sql = f.read()

    statements = [s.strip() for s in sql.split(';') if s.strip()]
    
    for stmt in statements:
        print(f"Executing: {stmt[:50]}...")
        try:
            execute_query(stmt)
            print("OK")
        except Exception as e:
            print(f"Error: {e}")

if __name__ == "__main__":
    run_migration()
