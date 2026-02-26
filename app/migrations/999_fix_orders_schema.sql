-- Migration to fix Orders table for Shopkeepers and Dealers
-- 1. Drop the strict Foreign Key to customers table
ALTER TABLE orders DROP CONSTRAINT IF EXISTS orders_customer_id_fkey;

-- 2. (Optional) Re-add a more flexible name for the column if we wanted, but not needed now.
-- 3. Ensure supplier_dealer_id column exists (just in case migration 021 was partial)
DO $$ 
BEGIN 
    IF NOT EXISTS (SELECT 1 FROM information_schema.columns WHERE table_name='orders' AND column_name='supplier_dealer_id') THEN
        ALTER TABLE orders ADD COLUMN supplier_dealer_id UUID REFERENCES users(id);
    END IF;
END $$;
