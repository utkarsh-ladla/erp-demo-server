-- Migration: Product Soft Delete
-- Description: Adds is_deleted and deleted_at fields to products table
-- Date: 2026-02-10

ALTER TABLE products ADD COLUMN IF NOT EXISTS is_deleted BOOLEAN DEFAULT FALSE;
ALTER TABLE products ADD COLUMN IF NOT EXISTS deleted_at TIMESTAMP NULL;

CREATE INDEX IF NOT EXISTS idx_products_is_deleted ON products(is_deleted);
