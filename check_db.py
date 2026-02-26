from app.core.database import execute_query
rows = execute_query("SELECT employee_id, photo_path FROM office_employees")
print(rows)
