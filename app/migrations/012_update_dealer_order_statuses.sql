-- Migration: Update Dealer Order Statuses
-- Description: Add Draft and Cancelled to dealer_orders status constraint
-- Date: 2026-02-12

ALTER TABLE dealer_orders DROP CONSTRAINT IF EXISTS chk_dealer_order_status;
ALTER TABLE dealer_orders ADD CONSTRAINT chk_dealer_order_status CHECK (status IN ('Draft', 'Pending', 'Approved', 'Dispatched', 'Delivered', 'Cancelled'));
