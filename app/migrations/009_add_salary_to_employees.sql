-- Migration: Add salary to office_employees
-- Date: 2026-02-11

ALTER TABLE office_employees ADD COLUMN IF NOT EXISTS salary DECIMAL(12, 2) DEFAULT 0;
