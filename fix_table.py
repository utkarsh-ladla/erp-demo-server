from app.core.database import execute_query
import json

try:
    # Run the SQL directly
    sql = """
    CREATE TABLE IF NOT EXISTS office_dealer_tracking (
        id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
        dealer_name VARCHAR(255) NOT NULL,
        area VARCHAR(255),
        mobile VARCHAR(20),
        opening_order TEXT,
        current_stock TEXT,
        payment_status VARCHAR(100),
        retailer_coverage TEXT,
        feedback TEXT,
        next_visit_date DATE,
        representative_name VARCHAR(255),
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );
    """
    # execute_query doesn't return anything for CREATE TABLE usually
    execute_query(sql)
    
    # Verify
    res = execute_query("SELECT count(*) FROM office_dealer_tracking")
    with open('migration_status.json', 'w') as f:
        json.dump({"status": "SUCCESS", "result": res}, f)
except Exception as e:
    with open('migration_status.json', 'w') as f:
        json.dump({"status": "FAILED", "error": str(e)}, f)
