import psycopg2
import os
from urllib.parse import urlparse

db_url = "postgresql://postgres:2cuY6sFDxjyFPYp@erp-database.c9myg4cem1h8.ap-south-1.rds.amazonaws.com:5432/db_erp"

with open('/home/eulogik/Development/dumpo/erp-backend/app/migrations/015_orders_scheme_support.sql', 'r') as f:
    sql = f.read()

conn = psycopg2.connect(db_url)
conn.autocommit = True
cur = conn.cursor()
try:
    cur.execute(sql)
    print("Migration successful")
except Exception as e:
    print(f"Migration failed: {e}")
finally:
    cur.close()
    conn.close()
