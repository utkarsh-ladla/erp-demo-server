from app.core.database import execute_query
import json

try:
    sql = """
    CREATE TABLE IF NOT EXISTS office_monthly_targets (
        id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
        month_year VARCHAR(7) NOT NULL,
        total_dealers_active INTEGER,
        total_quintal_sales DECIMAL(12,2),
        total_retailer_connected INTEGER,
        collection_status TEXT,
        target_achieved VARCHAR(10),
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );
    """
    execute_query(sql)
    res = execute_query("SELECT count(*) FROM office_monthly_targets")
    print(json.dumps({"status": "SUCCESS", "result": res}))
except Exception as e:
    print(json.dumps({"status": "FAILED", "error": str(e)}))
