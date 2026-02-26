from app.core.database import execute_query
import json
from datetime import date, datetime

def default(obj):
    if isinstance(obj, (date, datetime)):
        return obj.isoformat()
    return str(obj)

res = execute_query('SELECT * FROM telecaller_calls ORDER BY created_at DESC LIMIT 5')
print("CALLS:", json.dumps(res, default=default))

res2 = execute_query('SELECT CURRENT_TIMESTAMP, NOW()')
print("NOW:", json.dumps(res2, default=default))

res3 = execute_query('SHOW TIMEZONE')
print("TZ:", json.dumps(res3, default=default))
