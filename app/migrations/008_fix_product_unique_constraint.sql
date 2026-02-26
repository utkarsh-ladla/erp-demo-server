-- Migration: Fix Product Code Uniqueness for Soft Delete
-- Description: Replaces UNIQUE constraint with partial index to allow re-creation after soft delete.
-- Date: 2026-02-10

-- Drop existing unique constraint if it exists as a named constraint
-- Usually it's named 'products_code_key' by default in Postgres
DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'products_code_key') THEN
        ALTER TABLE products DROP CONSTRAINT products_code_key;
    END IF;
END $$;

-- Drop existing unique index if it was manually created
DROP INDEX IF EXISTS idx_products_code;

-- Create partial unique index
CREATE UNIQUE INDEX idx_products_code_active_unique ON products(code) WHERE is_deleted = FALSE;
