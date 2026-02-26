import os
import sys
from dotenv import load_dotenv

# Add current directory to path
sys.path.append(os.getcwd())

from app.core.database import execute_query

def run_migration():
    load_dotenv()
    migration_file = 'app/migrations/016_dealer_tracking.sql'
    print(f"--- START MIGRATION: {migration_file} ---")
    
    if not os.path.exists(migration_file):
        print(f"FAILED: {migration_file} not found")
        return

    try:
        with open(migration_file, 'r', encoding='utf-8') as f:
            sql = f.read()

        # Split by semicolon and filter empty statements
        statements = [s.strip() for s in sql.split(';') if s.strip()]
        
        for stmt in statements:
            print(f"EXECUTING: {stmt[:50]}...")
            execute_query(stmt)
            print("OK.")
        
        print("--- MIGRATION COMPLETED SUCCESSFULLY ---")
    except Exception as e:
        print(f"--- MIGRATION FAILED: {str(e)} ---")

if __name__ == "__main__":
    run_migration()
