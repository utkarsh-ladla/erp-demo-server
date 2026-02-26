-- Migration: 018_restrict_product_units
-- Date: 2026-02-15
-- Purpose: Strictly restrict units to 1kg, 500gm, 110gm.

ALTER TABLE products DROP CONSTRAINT IF EXISTS check_unit;
ALTER TABLE products ADD CONSTRAINT check_unit CHECK (unit IN ('1kg', '500gm', '110gm'));
