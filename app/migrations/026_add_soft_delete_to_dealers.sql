-- Migration: 026_add_soft_delete_to_dealers
-- Date: 2026-02-17
-- Purpose: Add soft delete support to dealers table

-- Add deleted_at and deleted_by columns to dealers table
ALTER TABLE dealers ADD COLUMN IF NOT EXISTS deleted_at TIMESTAMP DEFAULT NULL;
ALTER TABLE dealers ADD COLUMN IF NOT EXISTS deleted_by UUID REFERENCES users(id);

-- Create index for better query performance
CREATE INDEX IF NOT EXISTS idx_dealers_deleted_at ON dealers(deleted_at);

-- Update existing queries to exclude soft-deleted dealers
COMMENT ON COLUMN dealers.deleted_at IS 'Timestamp when the dealer was soft-deleted';
COMMENT ON COLUMN dealers.deleted_by IS 'User ID who deleted the dealer';
