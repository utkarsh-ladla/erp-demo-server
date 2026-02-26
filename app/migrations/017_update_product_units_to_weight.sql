-- Migration: 017_update_product_units_to_weight
-- Date: 2026-02-15
-- Purpose: Support specific weight units as requested (1 kg, 500 grm, 110 grm).

ALTER TABLE products DROP CONSTRAINT IF EXISTS check_unit;
-- Keeping old ones for compatibility and adding new specific weight strings
ALTER TABLE products ADD CONSTRAINT check_unit CHECK (unit IN ('kg', 'grm', 'ltr', 'pcs', 'box', 'bag', 'carton', '1 kg', '500 grm', '110 grm'));
