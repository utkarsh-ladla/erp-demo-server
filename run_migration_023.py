import os
import sys
from app.core.database import execute_query

def run_migration():
    migration_file = os.path.join(os.path.dirname(__file__), "app", "migrations", "023_enhance_hr_management.sql")
    if not os.path.exists(migration_file):
        print(f"Error: Migration file not found at {migration_file}")
        return

    with open(migration_file, "r") as f:
        sql = f.read()
    
    print(f"Executing migration from {migration_file}...")
    try:
        execute_query(sql)
        print("Migration 023 successful.")
    except Exception as e:
        print(f"Migration 023 failed with error: {str(e)}")
        # Print stack trace for better debugging
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    run_migration()
