from app.core.database import execute_query

try:
    execute_query("ALTER TABLE orders ADD COLUMN supplier_dealer_id UUID REFERENCES users(id);")
    print("Migration successful: Added supplier_dealer_id to orders table.")
except Exception as e:
    print(f"Migration failed or already applied: {e}")
