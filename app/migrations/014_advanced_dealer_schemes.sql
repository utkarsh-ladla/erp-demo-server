-- Migration: 014_advanced_dealer_schemes
-- Date: 2026-02-14
-- Purpose: Expand dealer_schemes and update dealer_orders to support Quantity, Discount, and Target based schemes.

-- 1. Expand dealer_schemes table
ALTER TABLE dealer_schemes ADD COLUMN IF NOT EXISTS scheme_type VARCHAR(20) NOT NULL DEFAULT 'Quantity'; -- 'Quantity', 'Discount', 'Target'
ALTER TABLE dealer_schemes ADD COLUMN IF NOT EXISTS product_id UUID REFERENCES products(id); -- NULL means all products
ALTER TABLE dealer_schemes ADD COLUMN IF NOT EXISTS min_quantity DECIMAL(12,2);
ALTER TABLE dealer_schemes ADD COLUMN IF NOT EXISTS free_quantity DECIMAL(12,2);
ALTER TABLE dealer_schemes ADD COLUMN IF NOT EXISTS min_order_value DECIMAL(12,2);
ALTER TABLE dealer_schemes ADD COLUMN IF NOT EXISTS discount_percentage DECIMAL(5,2);
ALTER TABLE dealer_schemes ADD COLUMN IF NOT EXISTS target_quantity DECIMAL(12,2);
ALTER TABLE dealer_schemes ADD COLUMN IF NOT EXISTS reward_incentive DECIMAL(12,2);
ALTER TABLE dealer_schemes ADD COLUMN IF NOT EXISTS updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP;

-- 2. Update dealer_orders to track applied schemes
ALTER TABLE dealer_orders ADD COLUMN IF NOT EXISTS applied_scheme_id UUID REFERENCES dealer_schemes(id);
ALTER TABLE dealer_orders ADD COLUMN IF NOT EXISTS free_quantity_given DECIMAL(12,2) DEFAULT 0;
ALTER TABLE dealer_orders ADD COLUMN IF NOT EXISTS discount_amount_applied DECIMAL(12,2) DEFAULT 0;

-- 3. Add constraint for scheme_type
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'chk_scheme_type') THEN
        ALTER TABLE dealer_schemes ADD CONSTRAINT chk_scheme_type CHECK (scheme_type IN ('Quantity', 'Discount', 'Target'));
    END IF;
END $$;

-- 4. Trigger for updated_at
DROP TRIGGER IF EXISTS update_dealer_schemes_updated_at ON dealer_schemes;
CREATE TRIGGER update_dealer_schemes_updated_at BEFORE UPDATE ON dealer_schemes FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
