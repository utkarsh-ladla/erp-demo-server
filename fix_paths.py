from app.core.database import execute_query

# Fix photo_path
execute_query("""
    UPDATE office_employees 
    SET photo_path = REPLACE(photo_path, '/app/', '')
    WHERE photo_path LIKE '/app/%'
""")

# Fix id_card_path
execute_query("""
    UPDATE office_employees 
    SET id_card_path = REPLACE(id_card_path, '/app/', '')
    WHERE id_card_path LIKE '/app/%'
""")

# Also ensure it's not doubled like '/app/app/'
execute_query("""
    UPDATE office_employees 
    SET photo_path = REPLACE(photo_path, 'app/', '')
    WHERE photo_path LIKE 'app/%'
""")
execute_query("""
    UPDATE office_employees 
    SET id_card_path = REPLACE(id_card_path, 'app/', '')
    WHERE id_card_path LIKE 'app/%'
""")

print("Database paths cleaned successfully.")
