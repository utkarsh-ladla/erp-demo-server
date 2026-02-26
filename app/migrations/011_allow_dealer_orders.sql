-- Migration: Allow Dealer Orders
-- Description: Remove foreign key constraint on orders.customer_id to allow both customers and dealers
-- Date: 2026-02-12

-- Drop the foreign key constraint on orders.customer_id
ALTER TABLE orders DROP CONSTRAINT IF EXISTS orders_customer_id_fkey;

-- Note: Application logic now validates that customer_id exists in either customers or users (dealers) table
-- This allows orders to be placed for both customers and dealers
