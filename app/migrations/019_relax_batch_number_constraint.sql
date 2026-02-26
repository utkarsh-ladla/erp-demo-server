-- Migration: Relax Batch Number Constraint
-- Description: Removes the UNIQUE constraint on batch_number in the batches table to allow multiple products to share the same batch number.
-- Date: 2026-02-15

-- Drop the unique constraint if it exists
DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'batches_batch_number_key') THEN
        ALTER TABLE batches DROP CONSTRAINT batches_batch_number_key;
    END IF;
    
    -- Also check for unique index if constraint wasn't named explicitly
    -- Usually implicit unique index backs the constraint
    -- IF EXISTS (SELECT 1 FROM pg_indexes WHERE indexname = 'batches_batch_number_key') THEN
    --    DROP INDEX batches_batch_number_key; -- Handled by constraint drop usually
    -- END IF;
END $$;
