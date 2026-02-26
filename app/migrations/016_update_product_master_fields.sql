-- Migration: 016_update_product_master_fields
-- Date: 2026-02-15
-- Purpose: Add factory_name to products and update unit constraints to include 'grm'.

ALTER TABLE products ADD COLUMN IF NOT EXISTS factory_name VARCHAR(255);

-- Update unit check constraint
ALTER TABLE products DROP CONSTRAINT IF EXISTS check_unit;
ALTER TABLE products ADD CONSTRAINT check_unit CHECK (unit IN ('kg', 'grm', 'ltr', 'pcs', 'box', 'bag', 'carton'));
