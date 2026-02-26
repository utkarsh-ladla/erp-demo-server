import os
import sys
from dotenv import load_dotenv

# Add parent directory to path to import app
sys.path.append(os.getcwd())

from app.core.database import execute_query

def run_migration():
    migration_file = 'app/migrations/017_update_product_units_to_weight.sql'
    print(f"Running migration: {migration_file}")
    
    if not os.path.exists(migration_file):
        print(f"Error: {migration_file} not found")
        return

    with open(migration_file, 'r', encoding='utf-8') as f:
        sql = f.read()

    # Split by semicolon and filter empty statements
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
