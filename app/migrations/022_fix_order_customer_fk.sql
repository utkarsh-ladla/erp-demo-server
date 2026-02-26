-- Migration 022: Fix orders customer foreign key to allow both customers and dealers (users)
-- This drops the strict FK to the customers table because orders can now be for dealers too.

ALTER TABLE orders DROP CONSTRAINT IF EXISTS orders_customer_id_fkey;
