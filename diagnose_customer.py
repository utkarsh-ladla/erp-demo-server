from app.core.database import execute_query
import sys

target_id = '9a15a8e7-af5d-4046-9f80-bee3ff0e87d9'

print(f"DIAGNOSING ID: {target_id}")

cust = execute_query("SELECT id, name, deleted_at FROM customers WHERE id = %s", (target_id,))
print(f"In customers table: {cust}")

user = execute_query("SELECT id, name, role, is_active FROM users WHERE id = %s", (target_id,))
print(f"In users table: {user}")

if not cust and not user:
    print("ID NOT FOUND IN EITHER TABLE")
elif user and user[0]['role'] != 'dealer':
    print(f"ID FOUND IN users BUT ROLE IS {user[0]['role']}, NOT 'dealer'")
elif user and not user[0]['is_active']:
    print("ID FOUND IN users BUT is_active IS FALSE")
else:
    print("ID SEEMS VALID FOR validate_customer_or_dealer CHECK")
