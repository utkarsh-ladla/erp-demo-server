-- Migration 021: Add supplier_dealer_id to orders
ALTER TABLE orders ADD COLUMN supplier_dealer_id UUID REFERENCES users(id);
