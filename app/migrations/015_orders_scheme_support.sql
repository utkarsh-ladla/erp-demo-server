-- Migration: 015_orders_scheme_support
-- Date: 2026-02-14
-- Purpose: Add scheme tracking columns to the main orders table.

ALTER TABLE orders ADD COLUMN IF NOT EXISTS applied_scheme_id UUID REFERENCES dealer_schemes(id);
ALTER TABLE orders ADD COLUMN IF NOT EXISTS free_quantity_given DECIMAL(12,2) DEFAULT 0;
ALTER TABLE orders ADD COLUMN IF NOT EXISTS discount_amount_applied DECIMAL(12,2) DEFAULT 0;
