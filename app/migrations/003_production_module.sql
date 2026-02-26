-- Migration: Production Module
-- Description: Creates tables for tracking production, machines, labour, and BOM
-- Date: 2026-02-08

-- ============================================
-- 1. MACHINES TABLE
-- ============================================
CREATE TABLE IF NOT EXISTS machines (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name VARCHAR(255) NOT NULL,
    code VARCHAR(50) UNIQUE,
    status VARCHAR(20) DEFAULT 'active',
    total_production DECIMAL(15, 2) DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT check_machine_status CHECK (status IN ('active', 'inactive', 'maintenance'))
);

CREATE INDEX IF NOT EXISTS idx_machines_status ON machines(status);

-- ============================================
-- 2. PRODUCTION ENTRIES TABLE
-- ============================================
CREATE TABLE IF NOT EXISTS production_entries (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    date DATE NOT NULL,
    shift VARCHAR(20) NOT NULL,
    product_id UUID NOT NULL REFERENCES products(id),
    quantity DECIMAL(15, 2) NOT NULL,
    unit VARCHAR(20),
    batch_number VARCHAR(100),
    remarks TEXT,
    created_by UUID REFERENCES users(id),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT check_shift CHECK (shift IN ('morning', 'evening', 'night')),
    CONSTRAINT check_production_quantity CHECK (quantity >= 0)
);

CREATE INDEX IF NOT EXISTS idx_production_date ON production_entries(date);
CREATE INDEX IF NOT EXISTS idx_production_product ON production_entries(product_id);
CREATE INDEX IF NOT EXISTS idx_production_shift ON production_entries(shift);

-- ============================================
-- 3. MACHINE PRODUCTION TABLE
-- ============================================
CREATE TABLE IF NOT EXISTS machine_production (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    machine_id UUID NOT NULL REFERENCES machines(id),
    production_entry_id UUID REFERENCES production_entries(id) ON DELETE CASCADE,
    product_id UUID NOT NULL REFERENCES products(id),
    date DATE NOT NULL,
    shift VARCHAR(20) NOT NULL,
    quantity DECIMAL(15, 2) NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT check_machine_prod_qty CHECK (quantity >= 0)
);

CREATE INDEX IF NOT EXISTS idx_machine_prod_date ON machine_production(date);
CREATE INDEX IF NOT EXISTS idx_machine_prod_machine ON machine_production(machine_id);

-- ============================================
-- 4. LABOUR ATTENDANCE TABLE
-- ============================================
CREATE TABLE IF NOT EXISTS labour_attendance (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    date DATE NOT NULL,
    labour_name VARCHAR(255) NOT NULL,
    labour_count INTEGER DEFAULT 1,
    attendance_status VARCHAR(20) DEFAULT 'present',
    output_quantity DECIMAL(15, 2),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT check_attendance_status CHECK (attendance_status IN ('present', 'absent', 'half_day'))
);

CREATE INDEX IF NOT EXISTS idx_labour_date ON labour_attendance(date);

-- ============================================
-- 5. BATCHES TABLE
-- ============================================
CREATE TABLE IF NOT EXISTS batches (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    batch_number VARCHAR(100) UNIQUE NOT NULL,
    production_entry_id UUID REFERENCES production_entries(id),
    product_id UUID NOT NULL REFERENCES products(id),
    production_date DATE NOT NULL,
    quantity DECIMAL(15, 2) NOT NULL,
    status VARCHAR(20) DEFAULT 'active',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT check_batch_status CHECK (status IN ('active', 'consumed', 'expired'))
);

CREATE INDEX IF NOT EXISTS idx_batches_number ON batches(batch_number);
CREATE INDEX IF NOT EXISTS idx_batches_product ON batches(product_id);

-- ============================================
-- 6. BILL OF MATERIALS (BOM) TABLE
-- ============================================
CREATE TABLE IF NOT EXISTS bill_of_materials (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    finished_product_id UUID NOT NULL REFERENCES products(id),
    raw_material_id UUID NOT NULL REFERENCES products(id),
    quantity DECIMAL(15, 4) NOT NULL, -- Quantity needed for 1 unit of finished product
    unit VARCHAR(20),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT unique_bom_entry UNIQUE (finished_product_id, raw_material_id)
);

CREATE INDEX IF NOT EXISTS idx_bom_finished_prod ON bill_of_materials(finished_product_id);

-- ============================================
-- TRIGGERS FOR UPDATED_AT
-- ============================================
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS update_machines_updated_at ON machines;
CREATE TRIGGER update_machines_updated_at
    BEFORE UPDATE ON machines
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();

DROP TRIGGER IF EXISTS update_production_entries_updated_at ON production_entries;
CREATE TRIGGER update_production_entries_updated_at
    BEFORE UPDATE ON production_entries
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();

DROP TRIGGER IF EXISTS update_batches_updated_at ON batches;
CREATE TRIGGER update_batches_updated_at
    BEFORE UPDATE ON batches
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();
