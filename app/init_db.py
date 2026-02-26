from app.core.database import execute_query
from app.core.security import get_password_hash
import os

def init_db():
    """Initialize database with RBAC schema and seed data"""
    
    # Get all migration files
    migrations_dir = os.path.join(os.path.dirname(__file__), 'migrations')
    migration_files = sorted([f for f in os.listdir(migrations_dir) if f.endswith('.sql')])
    
    try:
        print("Starting database initialization...")
        print(f"Found {len(migration_files)} migration files.")
        
        for migration_file in migration_files:
            migration_path = os.path.join(migrations_dir, migration_file)
            print(f"\nExecuting migration: {migration_file}...")
            
            with open(migration_path, 'r', encoding='utf-8') as f:
                migration_sql = f.read()
            
            # Remove comments and split into statements
            lines = []
            for line in migration_sql.split('\n'):
                # Remove inline comments
                if '--' in line:
                    line = line.split('--')[0]
                
                line = line.strip()
                # Skip empty lines
                if line:
                    lines.append(line)
            
            # Join lines with newlines to preserve structure and split by semicolon
            clean_sql = '\n'.join(lines)
            statements = [stmt.strip() for stmt in clean_sql.split(';') if stmt.strip()]
            
            print(f"Executing {len(statements)} SQL statements...")
            executed = 0
            for i, statement in enumerate(statements, 1):
                try:
                    execute_query(statement)
                    executed += 1
                except Exception as e:
                    error_msg = str(e).lower()
                    # Ignore already exists errors (for idempotency)
                    if 'already exists' in error_msg or 'duplicate' in error_msg:
                        continue
                    # Log other errors but continue
                    print(f"Warning on statement {i}: {str(e)[:100]}")
            
            print(f"[OK] Completed {migration_file} ({executed}/{len(statements)} statements executed)")
        
        # Create sales and customers tables (existing functionality)
        create_sales_table_query = """
        CREATE TABLE IF NOT EXISTS sales (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            order_id VARCHAR(50) UNIQUE NOT NULL,
            customer_uuid UUID,
            customer_name VARCHAR(100) NOT NULL,
            amount DECIMAL(10, 2) NOT NULL,
            gst DECIMAL(10, 2) NOT NULL,
            total DECIMAL(10, 2) NOT NULL,
            status VARCHAR(50) DEFAULT 'Pending',
            payment_status VARCHAR(50) DEFAULT 'Unpaid',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        """
        
        create_customers_table_query = """
        CREATE TABLE IF NOT EXISTS customers (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            customer_id VARCHAR(50) UNIQUE NOT NULL,
            name VARCHAR(100) NOT NULL,
            email VARCHAR(255) UNIQUE NOT NULL,
            phone VARCHAR(20) NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        """
        
        execute_query(create_sales_table_query)
        execute_query(create_customers_table_query)
        print("[OK] Sales and customers tables created")
        
        # Create default super admin user if not exists
        create_super_admin()
        
        print("[SUCCESS] Database initialized successfully!")
        
    except Exception as e:
        print(f"[ERROR] Error initializing database: {e}")
        raise

def create_super_admin():
    """Create default super admin user if not exists"""
    try:
        # Check if super admin already exists
        check_query = "SELECT id FROM users WHERE email = %s"
        existing = execute_query(check_query, ('admin@dsbms.com',))
        
        if existing:
            print("[OK] Super admin user already exists")
            return
        
        # Create super admin user with role
        from app.core.security import get_password_hash
        hashed_password = get_password_hash('admin123')
        
        create_query = """
        INSERT INTO users (
            name, email, mobile, username, hashed_password, role,
            is_active, is_verified, created_at
        )
        VALUES (%s, %s, %s, %s, %s, %s, TRUE, TRUE, NOW())
        RETURNING id, email, username, role
        """
        
        result = execute_query(create_query, (
            'Super Admin',
            'admin@dsbms.com',
            '+919999999999',
            'admin',
            hashed_password,
            'super_admin'
        ))
        
        if result:
            print(f"[OK] Created super admin user: {result[0]['email']}")
            print("  Username: admin")
            print("  Password: admin123 (PLEASE CHANGE THIS!)")
        
    except Exception as e:
        print(f"Warning: Could not create super admin: {e}")

if __name__ == "__main__":
    init_db()
