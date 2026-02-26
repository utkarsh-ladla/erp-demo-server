import os
import sys
from app.core.database import execute_query

def run_migration():
    migration_file = os.path.join(os.path.dirname(__file__), "app", "migrations", "024_add_id_card_to_employees.sql")
    if not os.path.exists(migration_file):
        print(f"Error: Migration file not found at {migration_file}")
        return

    with open(migration_file, "r") as f:
        sql = f.read()
    
    print(f"Executing migration from {migration_file}...")
    try:
        execute_query(sql)
        print("Migration 024 successful.")
    except Exception as e:
        print(f"Migration 024 failed with error: {str(e)}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    run_migration()
