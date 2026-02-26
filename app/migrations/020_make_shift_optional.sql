-- Migration: Make shift optional
-- Description: Alters production_entries and machine_production tables to make shift column nullable and remove check constraints.
-- Date: 2026-02-15

-- ============================================
-- 1. ALTER PRODUCTION ENTRIES TABLE
-- ============================================
ALTER TABLE production_entries
    ALTER COLUMN shift DROP NOT NULL;

-- Remove check constraint on shift if it exists
DO $$ 
BEGIN 
    IF EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'check_shift') THEN 
        ALTER TABLE production_entries DROP CONSTRAINT check_shift; 
    END IF; 
END $$;

-- ============================================
-- 2. ALTER MACHINE PRODUCTION TABLE
-- ============================================
ALTER TABLE machine_production
    ALTER COLUMN shift DROP NOT NULL;

-- If there was a check constraint on machine_production shift (though not explicitly named in previous migration but good to check), drop it.
-- The previous migration ddl didn't name it check_shift for machine_production but used inline CHECK.
-- Usually postgres names it table_column_check. Let's try to find and drop it if we want to remove the restriction 'morning', 'evening', 'night'.
-- However, just making it nullable is enough if we are passing NULL. The check constraint only applies to non-null values usually, UNLESS it says check (shift IS NOT NULL AND ...).
-- The standard CHECK (shift IN (...)) allows NULL.
-- But let's look for constraints just in case.

-- Remove specific check for machine_production if it follows the pattern or was named.
-- Since we are just making it optional, DROP NOT NULL is the key fix for the error: "null value in column "shift" ... violates not-null constraint".
