-- Migration: Stock Management Module
-- Description: Creates tables for multi-location stock tracking and transaction history
-- Date: 2026-02-10

-- ============================================
-- 1. LOCATIONS TABLE
-- ============================================
CREATE TABLE IF NOT EXISTS locations (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name VARCHAR(255) NOT NULL,
    type VARCHAR(50) NOT NULL, -- factory, godown, dealer
    address TEXT,
    contact_person VARCHAR(255),
    contact_number VARCHAR(50),
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT check_location_type CHECK (type IN ('factory', 'godown', 'dealer', 'warehouse', 'shop'))
);

CREATE INDEX IF NOT EXISTS idx_locations_type ON locations(type);

-- ============================================
-- 2. PRODUCT STOCK BY LOCATION TABLE
-- ============================================
CREATE TABLE IF NOT EXISTS product_stock_locations (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    product_id UUID NOT NULL REFERENCES products(id),
    location_id UUID NOT NULL REFERENCES locations(id),
    quantity DECIMAL(15, 2) DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT unique_product_location UNIQUE (product_id, location_id),
    CONSTRAINT check_location_stock_qty CHECK (quantity >= 0)
);

CREATE INDEX IF NOT EXISTS idx_psl_product ON product_stock_locations(product_id);
CREATE INDEX IF NOT EXISTS idx_psl_location ON product_stock_locations(location_id);

-- ============================================
-- 3. STOCK TRANSACTIONS TABLE (LEDGER)
-- ============================================
CREATE TABLE IF NOT EXISTS stock_transactions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    date DATE NOT NULL,
    type VARCHAR(50) NOT NULL, -- inward, outward, transfer
    product_id UUID NOT NULL REFERENCES products(id),
    source_location_id UUID REFERENCES locations(id),      -- Null for initial inward from supplier
    destination_location_id UUID REFERENCES locations(id), -- Null for final outward to customer
    quantity DECIMAL(15, 2) NOT NULL,
    balance DECIMAL(15, 2), -- Balance at the affected location (or global? Ledger usually location specific. Let's keep it simple for now or track running balance)
    reason TEXT,
    reference_id VARCHAR(100), -- Order ID, Production ID, etc.
    created_by UUID REFERENCES users(id),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT check_transaction_type CHECK (type IN ('inward', 'outward', 'transfer', 'adjustment'))
);

CREATE INDEX IF NOT EXISTS idx_stock_trans_date ON stock_transactions(date);
CREATE INDEX IF NOT EXISTS idx_stock_trans_product ON stock_transactions(product_id);
CREATE INDEX IF NOT EXISTS idx_stock_trans_type ON stock_transactions(type);

-- ============================================
-- TRIGGERS FOR UPDATED_AT
-- ============================================
DROP TRIGGER IF EXISTS update_locations_updated_at ON locations;
CREATE TRIGGER update_locations_updated_at
    BEFORE UPDATE ON locations
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();

DROP TRIGGER IF EXISTS update_product_stock_locations_updated_at ON product_stock_locations;
CREATE TRIGGER update_product_stock_locations_updated_at
    BEFORE UPDATE ON product_stock_locations
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();

DROP TRIGGER IF EXISTS update_stock_transactions_updated_at ON stock_transactions;
CREATE TRIGGER update_stock_transactions_updated_at
    BEFORE UPDATE ON stock_transactions
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();
