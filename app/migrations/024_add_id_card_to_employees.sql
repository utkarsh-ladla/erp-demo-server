-- Migration: Add ID Card to Employees
-- Date: 2026-02-16

ALTER TABLE office_employees ADD COLUMN IF NOT EXISTS id_card_path VARCHAR(500);
