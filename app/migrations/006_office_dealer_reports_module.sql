-- Migration: Office, Dealer and Profit/Loss modules
-- Date: 2026-02-10

ALTER TABLE users ADD COLUMN IF NOT EXISTS dealer_code VARCHAR(50);
CREATE INDEX IF NOT EXISTS idx_users_dealer_code ON users(dealer_code);

DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'valid_role_check') THEN
        ALTER TABLE users DROP CONSTRAINT valid_role_check;
    END IF;

    ALTER TABLE users
    ADD CONSTRAINT valid_role_check CHECK (
        role IN (
            'super_admin', 'factory_manager', 'stock_manager', 'transport_manager',
            'office_admin', 'telecaller', 'salesman', 'dealer', 'accounts_manager'
        )
    );
END $$;

CREATE TABLE IF NOT EXISTS office_employees (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    employee_id VARCHAR(50) UNIQUE NOT NULL,
    employee_name VARCHAR(255) NOT NULL,
    department VARCHAR(100) NOT NULL,
    role_name VARCHAR(100) NOT NULL,
    mobile_number VARCHAR(20),
    joining_date DATE NOT NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'active',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT chk_office_employee_status CHECK (status IN ('active', 'inactive'))
);

CREATE TABLE IF NOT EXISTS office_attendance (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    employee_id VARCHAR(50) NOT NULL REFERENCES office_employees(employee_id),
    attendance_date DATE NOT NULL,
    status VARCHAR(20) NOT NULL,
    department VARCHAR(100) NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT chk_office_attendance_status CHECK (status IN ('Present', 'Absent')),
    CONSTRAINT uq_office_attendance UNIQUE (employee_id, attendance_date)
);

CREATE TABLE IF NOT EXISTS office_leaves (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    employee_id VARCHAR(50) NOT NULL REFERENCES office_employees(employee_id),
    leave_type VARCHAR(50) NOT NULL,
    from_date DATE NOT NULL,
    to_date DATE NOT NULL,
    reason TEXT,
    approval_status VARCHAR(20) NOT NULL DEFAULT 'Pending',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT chk_office_leave_status CHECK (approval_status IN ('Pending', 'Approved', 'Rejected'))
);

CREATE TABLE IF NOT EXISTS office_salary_records (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    employee_id VARCHAR(50) NOT NULL REFERENCES office_employees(employee_id),
    month_key VARCHAR(7) NOT NULL,
    fixed_salary DECIMAL(12,2) NOT NULL,
    deductions DECIMAL(12,2) NOT NULL DEFAULT 0,
    present_days INTEGER NOT NULL,
    working_days INTEGER NOT NULL,
    calculated_salary DECIMAL(12,2) NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS office_expenses (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    expense_type VARCHAR(100) NOT NULL,
    amount DECIMAL(12,2) NOT NULL,
    expense_date DATE NOT NULL,
    remarks TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS office_documents (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    employee_id VARCHAR(50) NOT NULL REFERENCES office_employees(employee_id),
    upload_type VARCHAR(100) NOT NULL,
    file_name VARCHAR(255) NOT NULL,
    file_path TEXT NOT NULL,
    file_type VARCHAR(255),
    file_size INTEGER NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS dealer_orders (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    order_number VARCHAR(50) UNIQUE NOT NULL,
    dealer_code VARCHAR(50) NOT NULL,
    product_id UUID NOT NULL REFERENCES products(id),
    quantity DECIMAL(12,2) NOT NULL,
    unit_price DECIMAL(12,2) NOT NULL,
    total_amount DECIMAL(12,2) NOT NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'Pending',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT chk_dealer_order_status CHECK (status IN ('Pending', 'Approved', 'Dispatched', 'Delivered'))
);

CREATE TABLE IF NOT EXISTS dealer_payment_entries (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    dealer_code VARCHAR(50) NOT NULL,
    amount DECIMAL(12,2) NOT NULL,
    mode VARCHAR(20) NOT NULL,
    reference_no VARCHAR(100),
    status VARCHAR(20) NOT NULL DEFAULT 'Pending',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT chk_dealer_payment_mode CHECK (mode IN ('Cash', 'UPI', 'Bank')),
    CONSTRAINT chk_dealer_payment_status CHECK (status IN ('Pending', 'Approved', 'Rejected'))
);

CREATE TABLE IF NOT EXISTS dealer_schemes (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    title VARCHAR(255) NOT NULL,
    details TEXT,
    valid_from DATE NOT NULL,
    valid_to DATE NOT NULL,
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE SEQUENCE IF NOT EXISTS dealer_order_number_seq START 1;

DROP TRIGGER IF EXISTS update_office_employees_updated_at ON office_employees;
CREATE TRIGGER update_office_employees_updated_at BEFORE UPDATE ON office_employees FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
DROP TRIGGER IF EXISTS update_office_attendance_updated_at ON office_attendance;
CREATE TRIGGER update_office_attendance_updated_at BEFORE UPDATE ON office_attendance FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
DROP TRIGGER IF EXISTS update_office_leaves_updated_at ON office_leaves;
CREATE TRIGGER update_office_leaves_updated_at BEFORE UPDATE ON office_leaves FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
DROP TRIGGER IF EXISTS update_office_expenses_updated_at ON office_expenses;
CREATE TRIGGER update_office_expenses_updated_at BEFORE UPDATE ON office_expenses FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
DROP TRIGGER IF EXISTS update_dealer_orders_updated_at ON dealer_orders;
CREATE TRIGGER update_dealer_orders_updated_at BEFORE UPDATE ON dealer_orders FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
DROP TRIGGER IF EXISTS update_dealer_payment_entries_updated_at ON dealer_payment_entries;
CREATE TRIGGER update_dealer_payment_entries_updated_at BEFORE UPDATE ON dealer_payment_entries FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
